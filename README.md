# 🏃‍♂️ Fitness Overlay Generator

An elegant, high-fidelity local desktop-web application designed to parse **Garmin, Suunto, Wahoo, Polar, Coros, and Strava** activity tracks in **.FIT**, **.GPX**, or **.TCX** formats, and render stunning, highly-customizable video overlays for your camera footage. 

Outputs are fully compatible with **DaVinci Resolve**, **Adobe Premiere Pro**, and **OBS Studio**, featuring native support for **ProRes 4444 transparent overlays** and interactive visual elements.

---

## ✨ Features

- **📂 Multi-Format Telemetry Parsing**: Effortlessly parses and processes binary `.fit` files, XML-based `.tcx` files, or standard `.gpx` tracks from Garmin, Suunto, Wahoo, Polar, Coros, and Strava.
- **📈 Real-time Subsecond Interpolation**: Smoothly calculates metrics (speed, heart rate, cadence, distance, and map position) for any frame rate (24, 25, 30, or 60 FPS), eliminating lag or stuttering.
- **🕒 Interactive Time Alignment**: Sync your watch telemetry with your video start time down to the subsecond using the real-time offset slider and seeker.
- **🎨 Modern Visual Styles**: Includes four professionally-designed glassmorphic visual themes:
  - **Cyberpunk Neon**: Dynamic Cyan and Pink accents with glowing neon details.
  - **Garmin Pro**: Muted sporty red and dark gray active telemetry layouts.
  - **Stealth Dark**: Carbon gray and toxic green high-contrast styling.
  - **Minimalist Clean**: Thin, elegant, highly-transparent borderless white typography.
- **📐 Flexible Multi-Layouts**:
  - **Bottom Bar**: A clean horizontal telemetry panel centered at the bottom of the screen.
  - **Sidebar**: A vertical control deck running along the left margin.
  - **Dashboard**: Independent floating glassmorphic widgets placed at the screen edges.
- **🗺️ Leaflet Live Map**: View your entire route on an interactive dark-themed map in the dashboard, with a real-time synchronized runner marker showing your location.
- **🎬 Professional DaVinci Resolve Exporters**:
  - **ProRes 4444 (.MOV)**: Premium, native, 100% transparent video with an alpha channel. Just drag and drop it above your timeline.
  - **PNG Sequence (.ZIP)**: A zip archive of transparent PNGs, universally supported by all editors as an image sequence.
  - **MP4 Green Screen (.MP4)**: Standard H.264 video with a solid chroma-keyable green backdrop.
  - **MP4 Black Screen (.MP4)**: Compact H.264 video with a solid black backdrop (blendable via *Screen* mode).

---

## 🚀 Quick Start

Ensure you have **Python 3.12+** and **FFmpeg** installed (FFmpeg is required to compile and render high-quality videos).

1. Open your terminal in the application directory.
2. Launch the unified setup and execution utility:
   ```bash
   python3 run.py
   ```
3. The script will automatically:
   - Verify and prepare the directories (`data/uploads`, `data/exports`, etc.).
   - Download the premium Google Fonts (**Montserrat** & **Share Tech Mono**) directly from secure CDNs.
   - Boot the local **FastAPI / Uvicorn** backend server.
   - Automatically open the gorgeous, dark glassmorphic dashboard in your default web browser at `http://localhost:8000`.

---

## 🎨 Importing Overlays into DaVinci Resolve

### Option A: ProRes 4444 (The Professional & Easiest Method) 🌟
1. Generate your overlay using the **ProRes 4444** format option.
2. Open DaVinci Resolve and import the downloaded `.mov` file into your Media Pool.
3. Drag and drop the `.mov` overlay clip onto a video track directly **above** your primary camera footage.
4. *Done!* DaVinci Resolve natively processes the alpha channel, leaving your gauges and map perfectly visible with a clean transparent backdrop—no keying, blending, or extra steps required.

### Option B: PNG Sequence
1. Download the generated `.zip` file containing the transparent PNG sequence and extract it.
2. In DaVinci Resolve's Media Pool, open the directory. Resolve will automatically detect the numbered files (e.g., `frame_00000.png` to `frame_00450.png`) and represent them as a **single virtual video clip**.
3. Drag this virtual clip onto the video track above your footage. It works exactly like a transparent ProRes video.

### Option C: Black Screen MP4 (Highly Compressed & Fast)
1. Download the generated `.mp4` black screen overlay.
2. Place the overlay track directly above your camera footage.
3. Select the overlay clip on the timeline, go to the **Inspector panel** (top right) -> **Video tab** -> **Composite section**.
4. Change the **Blend Mode** from *Normal* to **Screen** (or *Add* / *Linear Dodge*). The black background will instantly disappear, leaving your colored metrics and map visible.

### Option D: Green Screen MP4
1. Download the generated `.mp4` green screen overlay.
2. Drag the overlay track above your camera footage.
3. Click the **Color Page** or **Fusion Page** in Resolve.
4. Use the **3D Keyer** (on the Color page) or **Delta Keyer** (on the Fusion page) to select and key out the pure green color `rgb(0, 255, 0)`.

---

## 🛠️ Tech Stack & Architecture

- **Backend (Python 3.12)**:
  - **FastAPI / Uvicorn**: High-performance HTTP server for uploads and rendering APIs.
  - **Fitparse, GPXpy & TCX XML Engine**: Highly robust decoding parsers for binary `.FIT` protocols, XML-based `.TCX` logs, and standard `.GPX` files from Garmin, Suunto, Wahoo, Polar, etc.
  - **Pillow (PIL)**: High-speed graphics rendering engine with anti-aliasing and font styling.
  - **Numpy**: Fast vectorized arithmetic for geometry projection and subsecond interpolation.
  - **FFmpeg**: Piped subprocess encoding raw PIL pixels to ProRes or MP4, ensuring fast speeds without writing heavy intermediary files to disk.
- **Frontend (SPA Web Dashboard)**:
  - **HTML5 & Vanilla CSS**: Gorgeous modern glassmorphism UI with vibrant gradient blur animation.
  - **Vanilla Javascript (ES6)**: Real-time timelines, dynamic seeker bindings, and offscreen image pre-buffering to ensure smooth, flicker-free preview updates.
  - **Leaflet JS**: Beautiful dark-styled maps showing active routes and real-time cursor indicators.
  - **Lucide Icons**: Crisp vector interface styling.

---

## 📂 Project Structure

```
├── backend/
│   ├── main.py          # FastAPI application server and endpoints
│   ├── parser.py        # FIT & GPX telemetry parser and linear interpolator
│   ├── renderer.py      # Graphics generator using Pillow & Google Fonts
│   └── exporter.py      # Async background FFmpeg video rendering pipeline
├── frontend/
│   ├── index.html       # HTML5 glassmorphism dashboard
│   ├── style.css        # Vanilla CSS styles and interactive layout animations
│   └── app.js           # Interactive state manager, map bindings, and preview player
├── data/
│   ├── uploads/         # Temporary uploaded activity files
│   └── exports/         # Compiled video overlay mov/mp4/zip products
├── fonts/               # Downloaded typography assets
├── requirements.txt     # Python environment package list
└── run.py               # Root unified workspace executor
```

Enjoy tracking your fitness and creating cinematic sports overlays! 🚴‍♂️🏃‍♂️🏔️
