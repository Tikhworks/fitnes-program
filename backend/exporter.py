import os
import time
import uuid
import subprocess
import threading
import zipfile
import shutil
from typing import Dict, Any, List
from PIL import Image
from backend.parser import interpolate_at_offset
from backend.renderer import render_frame

export_jobs = {}

def get_job_status(job_id: str) -> Dict[str, Any]:
    """Retrieves the current status of an export job."""
    return export_jobs.get(job_id, {"status": "not_found", "progress": 0})

def run_export_thread(
    job_id: str,
    points: List[Dict[str, Any]],
    path: List[List[float]],
    bounds: Dict[str, float],
    config: Dict[str, Any],
    output_dir: str
):
    """
    Worker thread that runs the rendering and encoding process.
    """
    try:
        export_jobs[job_id]["status"] = "running"
        export_jobs[job_id]["progress"] = 0.0
        export_jobs[job_id]["cancelled"] = False
        
        width = config.get("width", 1920)
        height = config.get("height", 1080)
        fps = config.get("fps", 30)
        export_format = config.get("export_format", "prores") # prores, png_zip, mp4_green, mp4_black
        sync_offset = config.get("sync_offset", 0.0) # offset in seconds
        
        duration = points[-1]["time_offset"]
        total_frames = int(duration * fps)
        
        if total_frames <= 0:
            raise ValueError("Telemetry duration is too short for exporting.")
            
        print(f"Starting export job {job_id}: {total_frames} frames @ {fps} fps, format {export_format}")
        
        # Setup paths
        os.makedirs(output_dir, exist_ok=True)
        
        process = None
        temp_dir = None
        out_filepath = None
        
        if export_format == "prores":
            out_filename = f"overlay_{job_id}.mov"
            out_filepath = os.path.join(output_dir, out_filename)
            
            # FFmpeg ProRes 4444 transparent video encoding command
            cmd = [
                'ffmpeg', '-y',
                '-f', 'rawvideo',
                '-pix_fmt', 'rgba',
                '-s', f"{width}x{height}",
                '-r', str(fps),
                '-i', '-',
                '-c:v', 'prores_ks',
                '-profile:v', '4',
                '-vendor', 'ap10', # Apple ProRes standard identifier
                '-pix_fmt', 'yuva444p10le',
                out_filepath
            ]
            
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=width * height * 4)
            
            for frame_idx in range(total_frames):
                if export_jobs[job_id].get("cancelled", False):
                    raise InterruptedError("Export job cancelled by user.")
                    
                t = frame_idx / fps
                data_point = interpolate_at_offset(points, t + sync_offset)
                
                # Render frame
                frame_img = render_frame(t, data_point, points, path, bounds, width, height, config)
                
                # Write raw pixels to stdin
                rgba_data = frame_img.tobytes()
                process.stdin.write(rgba_data)
                
                # Update progress
                export_jobs[job_id]["progress"] = round((frame_idx + 1) / total_frames * 100, 1)
                
            process.stdin.close()
            process.wait()
            
            if process.returncode != 0:
                raise RuntimeError(f"FFmpeg exited with non-zero code {process.returncode}")
                
            export_jobs[job_id]["status"] = "done"
            export_jobs[job_id]["filepath"] = out_filepath
            export_jobs[job_id]["filename"] = out_filename
            
        elif export_format in ["mp4_green", "mp4_black"]:
            out_filename = f"overlay_{job_id}.mp4"
            out_filepath = os.path.join(output_dir, out_filename)
            
            bg_color = (0, 255, 0, 255) if export_format == "mp4_green" else (0, 0, 0, 255)
            
            # H.264 MP4 encoding command (fast, highly compatible)
            cmd = [
                'ffmpeg', '-y',
                '-f', 'rawvideo',
                '-pix_fmt', 'rgb24',
                '-s', f"{width}x{height}",
                '-r', str(fps),
                '-i', '-',
                '-c:v', 'libx264',
                '-pix_fmt', 'yuv420p',
                '-crf', '18', # High quality
                '-preset', 'veryfast',
                out_filepath
            ]
            
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=width * height * 3)
            
            for frame_idx in range(total_frames):
                if export_jobs[job_id].get("cancelled", False):
                    raise InterruptedError("Export job cancelled by user.")
                    
                t = frame_idx / fps
                data_point = interpolate_at_offset(points, t + sync_offset)
                
                frame_img = render_frame(t, data_point, points, path, bounds, width, height, config)
                
                # Composite onto background color
                bg = Image.new('RGBA', (width, height), bg_color)
                composite_img = Image.alpha_composite(bg, frame_img).convert('RGB')
                
                rgb_data = composite_img.tobytes()
                process.stdin.write(rgb_data)
                
                export_jobs[job_id]["progress"] = round((frame_idx + 1) / total_frames * 100, 1)
                
            process.stdin.close()
            process.wait()
            
            if process.returncode != 0:
                raise RuntimeError(f"FFmpeg exited with non-zero code {process.returncode}")
                
            export_jobs[job_id]["status"] = "done"
            export_jobs[job_id]["filepath"] = out_filepath
            export_jobs[job_id]["filename"] = out_filename
            
        elif export_format == "png_zip":
            # Render PNG sequence, save in a directory, then zip
            temp_dir = os.path.join(output_dir, f"temp_{job_id}")
            os.makedirs(temp_dir, exist_ok=True)
            
            for frame_idx in range(total_frames):
                if export_jobs[job_id].get("cancelled", False):
                    raise InterruptedError("Export job cancelled by user.")
                    
                t = frame_idx / fps
                data_point = interpolate_at_offset(points, t + sync_offset)
                
                frame_img = render_frame(t, data_point, points, path, bounds, width, height, config)
                
                frame_filename = f"frame_{frame_idx:05d}.png"
                frame_img.save(os.path.join(temp_dir, frame_filename), "PNG")
                
                export_jobs[job_id]["progress"] = round((frame_idx + 1) / total_frames * 100, 1)
                
            # Create zip archive
            out_filename = f"overlay_{job_id}.zip"
            out_filepath = os.path.join(output_dir, out_filename)
            
            # Zip all frames
            with zipfile.ZipFile(out_filepath, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for file in sorted(os.listdir(temp_dir)):
                    zip_file.write(os.path.join(temp_dir, file), file)
                    
            # Clean up temp folder
            shutil.rmtree(temp_dir)
            temp_dir = None
            
            export_jobs[job_id]["status"] = "done"
            export_jobs[job_id]["filepath"] = out_filepath
            export_jobs[job_id]["filename"] = out_filename
            
    except InterruptedError as ie:
        print(f"Export job {job_id} was cancelled by user.")
        export_jobs[job_id]["status"] = "cancelled"
        export_jobs[job_id]["error"] = "Render cancelled by user."
        
        # Clean up FFmpeg process
        if process:
            try:
                process.stdin.close()
                process.terminate()
                process.wait()
            except:
                pass
                
        # Clean up temporary frames directory
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
            except:
                pass
                
        # Clean up partial output file
        if out_filepath and os.path.exists(out_filepath):
            try:
                os.remove(out_filepath)
            except:
                pass
                
    except Exception as e:
        print(f"Export job {job_id} failed with error: {e}")
        export_jobs[job_id]["status"] = "error"
        export_jobs[job_id]["error"] = str(e)
        
        if process:
            try:
                process.stdin.close()
                process.terminate()
                process.wait()
            except:
                pass
                
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
            except:
                pass
                
        if out_filepath and os.path.exists(out_filepath):
            try:
                os.remove(out_filepath)
            except:
                pass

def start_export_job(
    points: List[Dict[str, Any]],
    path: List[List[float]],
    bounds: Dict[str, float],
    config: Dict[str, Any],
    output_dir: str
) -> str:
    """
    Initializes and starts an export job in a separate background thread.
    Returns the generated Job ID.
    """
    job_id = str(uuid.uuid4())
    export_jobs[job_id] = {
        "status": "pending",
        "progress": 0.0,
        "filepath": "",
        "filename": "",
        "error": "",
        "cancelled": False
    }
    
    t = threading.Thread(
        target=run_export_thread,
        args=(job_id, points, path, bounds, config, output_dir),
        daemon=True
    )
    t.start()
    return job_id

def cancel_export_job(job_id: str):
    """
    Cancels an active background overlay export job.
    """
    if job_id in export_jobs:
        export_jobs[job_id]["cancelled"] = True
        if export_jobs[job_id]["status"] in ["pending", "running"]:
            export_jobs[job_id]["status"] = "cancelled"
