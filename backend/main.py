import os
import io
import uuid
import shutil
from typing import Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from backend.parser import parse_fit_file, parse_gpx_file, parse_tcx_file, process_and_interpolate_activity, interpolate_at_offset
from backend.renderer import render_frame
from backend.exporter import start_export_job, get_job_status, cancel_export_job

# Initialize FastAPI
app = FastAPI(title="Fitness Overlay Generator", description="Generate high-fidelity transparent video overlays from Garmin, Suunto, and standard FIT/GPX/TCX files for DaVinci Resolve.")

# Add CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
UPLOAD_DIR = os.path.join(DATA_DIR, 'uploads')
EXPORT_DIR = os.path.join(DATA_DIR, 'exports')

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

# In-memory storage for active session parsed activities
active_activities = {}

@app.post("/api/upload")
async def upload_telemetry_file(file: UploadFile = File(...)):
    """
    Uploads a .FIT, .GPX or .TCX telemetry file and returns its parsed data and metrics.
    """
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()
    
    if ext not in ['.fit', '.gpx', '.tcx']:
        raise HTTPException(status_code=400, detail="Only FIT, GPX, and TCX activity files are supported.")
        
    activity_id = str(uuid.uuid4())
    temp_path = os.path.join(UPLOAD_DIR, f"{activity_id}{ext}")
    
    # Save uploaded file
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    try:
        # Parse based on extension
        if ext == '.fit':
            raw_points = parse_fit_file(temp_path)
        elif ext == '.gpx':
            raw_points = parse_gpx_file(temp_path)
        else:
            raw_points = parse_tcx_file(temp_path)
            
        if not raw_points:
            raise ValueError("No GPS or activity record points found in the telemetry file.")
            
        # Process and interpolate data
        activity_data = process_and_interpolate_activity(raw_points)
        active_activities[activity_id] = activity_data
        
        # Clean up the file after parsing to save space
        os.remove(temp_path)
        
        # Send decimated path to frontend for fast rendering of route preview (max 200 points)
        full_path = activity_data['path']
        step = max(1, len(full_path) // 200)
        decimated_path = full_path[::step]
        
        return JSONResponse(content={
            "success": True,
            "activity_id": activity_id,
            "filename": filename,
            "stats": activity_data['stats'],
            "decimated_path": decimated_path
        })
        
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(status_code=500, detail=f"Failed to parse telemetry file: {str(e)}")

@app.get("/api/preview")
async def get_preview_frame(
    activity_id: str = Query(...),
    t: float = Query(0.0),
    theme: str = Query('cyberpunk'),
    layout: str = Query('horizontal_bar'),
    bg_opacity: float = Query(0.6),
    show_hr: bool = Query(True),
    show_speed: bool = Query(True),
    show_distance: bool = Query(True),
    show_cadence: bool = Query(True),
    show_altitude: bool = Query(True),
    show_map: bool = Query(True),
    show_time: bool = Query(True),
    show_elapsed: bool = Query(True),
    show_ms: bool = Query(True),
    sync_offset: float = Query(0.0),
    width: int = Query(1920),
    height: int = Query(1080),
    speed_unit: str = Query('kmh'),
    label_hr: str = Query('HEART RATE'),
    label_speed: str = Query('SPEED'),
    label_distance: str = Query('DISTANCE'),
    label_cadence: str = Query('CADENCE'),
    label_altitude: str = Query('ELEVATION'),
    label_elapsed: str = Query('ELAPSED TIME'),
    label_clock: str = Query('CLOCK'),
    pos_hr_x: int = Query(50),
    pos_hr_y: int = Query(50),
    pos_speed_x: int = Query(50),
    pos_speed_y: int = Query(850),
    pos_map_x: int = Query(1530),
    pos_map_y: int = Query(50),
    pos_time_x: int = Query(1570),
    pos_time_y: int = Query(930)
):
    """
    Generates and stream a single real-time preview PNG frame.
    """
    if activity_id not in active_activities:
        raise HTTPException(status_code=404, detail="Activity not found or session expired.")
        
    activity = active_activities[activity_id]
    points = activity['points']
    path = activity['path']
    bounds = activity['stats']['bounds']
    
    # Calculate data offset based on requested timestamp and sync offset
    data_offset = t + sync_offset
    data_point = interpolate_at_offset(points, data_offset)
    
    config = {
        'theme': theme,
        'layout': layout,
        'bg_opacity': bg_opacity,
        'show_hr': show_hr,
        'show_speed': show_speed,
        'show_distance': show_distance,
        'show_cadence': show_cadence,
        'show_altitude': show_altitude,
        'show_map': show_map,
        'show_time': show_time,
        'show_elapsed': show_elapsed,
        'show_ms': show_ms,
        'sync_offset': sync_offset,
        'speed_unit': speed_unit,
        'label_hr': label_hr,
        'label_speed': label_speed,
        'label_distance': label_distance,
        'label_cadence': label_cadence,
        'label_altitude': label_altitude,
        'label_elapsed': label_elapsed,
        'label_clock': label_clock,
        'pos_hr_x': pos_hr_x,
        'pos_hr_y': pos_hr_y,
        'pos_speed_x': pos_speed_x,
        'pos_speed_y': pos_speed_y,
        'pos_map_x': pos_map_x,
        'pos_map_y': pos_map_y,
        'pos_time_x': pos_time_x,
        'pos_time_y': pos_time_y
    }
    
    try:
        frame_img = render_frame(t, data_point, points, path, bounds, width, height, config)
        
        # Save to buffer
        img_buffer = io.BytesIO()
        frame_img.save(img_buffer, format="PNG")
        img_buffer.seek(0)
        
        return Response(content=img_buffer.getvalue(), media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to render preview frame: {str(e)}")
 
@app.post("/api/export")
async def export_overlay(data: Dict[str, Any]):
    """
    Starts background rendering of overlay video or PNG ZIP sequence.
    """
    activity_id = data.get("activity_id")
    if not activity_id or activity_id not in active_activities:
        raise HTTPException(status_code=404, detail="Activity not found or session expired.")
        
    activity = active_activities[activity_id]
    points = activity['points']
    path = activity['path']
    bounds = activity['stats']['bounds']
    
    config = {
        'theme': data.get('theme', 'cyberpunk'),
        'layout': data.get('layout', 'horizontal_bar'),
        'bg_opacity': data.get('bg_opacity', 0.6),
        'show_hr': data.get('show_hr', True),
        'show_speed': data.get('show_speed', True),
        'show_distance': data.get('show_distance', True),
        'show_cadence': data.get('show_cadence', True),
        'show_altitude': data.get('show_altitude', True),
        'show_map': data.get('show_map', True),
        'show_time': data.get('show_time', True),
        'show_elapsed': data.get('show_elapsed', True),
        'show_ms': data.get('show_ms', True),
        'sync_offset': data.get('sync_offset', 0.0),
        'width': data.get('width', 1920),
        'height': data.get('height', 1080),
        'fps': data.get('fps', 30),
        'export_format': data.get('export_format', 'prores'),
        'speed_unit': data.get('speed_unit', 'kmh'),
        'label_hr': data.get('label_hr', 'HEART RATE'),
        'label_speed': data.get('label_speed', 'SPEED'),
        'label_distance': data.get('label_distance', 'DISTANCE'),
        'label_cadence': data.get('label_cadence', 'CADENCE'),
        'label_altitude': data.get('label_altitude', 'ELEVATION'),
        'label_elapsed': data.get('label_elapsed', 'ELAPSED TIME'),
        'label_clock': data.get('label_clock', 'CLOCK'),
        'pos_hr_x': data.get('pos_hr_x', 50),
        'pos_hr_y': data.get('pos_hr_y', 50),
        'pos_speed_x': data.get('pos_speed_x', 50),
        'pos_speed_y': data.get('pos_speed_y', 850),
        'pos_map_x': data.get('pos_map_x', 1530),
        'pos_map_y': data.get('pos_map_y', 50),
        'pos_time_x': data.get('pos_time_x', 1570),
        'pos_time_y': data.get('pos_time_y', 930)
    }
    
    # Start the thread
    job_id = start_export_job(points, path, bounds, config, EXPORT_DIR)
    
    return JSONResponse(content={
        "success": True,
        "job_id": job_id
    })

@app.get("/api/export/status/{job_id}")
async def check_export_status(job_id: str):
    """
    Retrieves status and progress of the background overlay export job.
    """
    status_info = get_job_status(job_id)
    return JSONResponse(content=status_info)

@app.post("/api/export/cancel/{job_id}")
async def cancel_export(job_id: str):
    """
    Cancels an active background overlay export job.
    """
    cancel_export_job(job_id)
    return JSONResponse(content={"success": True, "detail": "Export job cancellation requested."})

@app.get("/api/download/{job_id}")
async def download_export_file(job_id: str):
    """
    Downloads the compiled video overlay file or PNG zip sequence.
    """
    status_info = get_job_status(job_id)
    if status_info.get("status") != "done":
        raise HTTPException(status_code=400, detail="Export job is not finished or does not exist.")
        
    filepath = status_info.get("filepath")
    filename = status_info.get("filename")
    
    if not filepath or not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Overlay file not found on server disk.")
        
    return FileResponse(
        path=filepath,
        filename=filename,
        media_type="application/octet-stream"
    )

# Serve Frontend static files if built, otherwise index will be served
frontend_dir = os.path.join(BASE_DIR, 'frontend')
os.makedirs(frontend_dir, exist_ok=True)

app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
