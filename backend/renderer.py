import os
import math
import datetime
import urllib.request
from typing import Dict, Any, List, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageChops

# Font definition and downloader
FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'fonts')
os.makedirs(FONTS_DIR, exist_ok=True)

FONT_URLS = {
    'Montserrat-Bold.ttf': 'https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-Bold.ttf',
    'Montserrat-SemiBold.ttf': 'https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-SemiBold.ttf',
    'Montserrat-Regular.ttf': 'https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-Regular.ttf',
    'ShareTechMono-Regular.ttf': 'https://raw.githubusercontent.com/google/fonts/main/ofl/sharetechmono/ShareTechMono-Regular.ttf'
}

# Alternate URLs in case primary is blocked or slow
ALT_FONT_URLS = {
    'Montserrat-Bold.ttf': 'https://fonts.gstatic.com/s/montserrat/v26/JTUHjIg1_i6t8kCHKm4MV96RxZDw.ttf',
    'Montserrat-SemiBold.ttf': 'https://fonts.gstatic.com/s/montserrat/v26/JTURjIg1_i6t8kCHKm4MV_d1xFgc.ttf',
    'Montserrat-Regular.ttf': 'https://fonts.gstatic.com/s/montserrat/v26/JTUSjIg1_i6t8kCHKm4MV96RxZDw0o80.ttf',
    'ShareTechMono-Regular.ttf': 'https://fonts.gstatic.com/s/sharetechmono/v15/J5F3LzFdnY3NY6c85dMXt0huk7tyaz8.ttf'
}

def download_fonts():
    """Downloads required fonts if they don't exist yet."""
    for font_name, url in FONT_URLS.items():
        dest = os.path.join(FONTS_DIR, font_name)
        if not os.path.exists(dest):
            print(f"Downloading {font_name}...")
            try:
                urllib.request.urlretrieve(url, dest)
            except Exception as e:
                print(f"Primary URL failed for {font_name}, trying fallback: {e}")
                try:
                    urllib.request.urlretrieve(ALT_FONT_URLS[font_name], dest)
                except Exception as e2:
                    print(f"Fallback URL failed for {font_name}: {e2}")

# Attempt downloading fonts at import
try:
    download_fonts()
except Exception as e:
    print(f"Could not check/download fonts: {e}")

def get_font(name: str, size: int) -> ImageFont.ImageFont:
    """Returns an ImageFont instance, falling back to default if unavailable."""
    path = os.path.join(FONTS_DIR, name)
    if os.path.exists(path):
        try:
            return ImageFont.truetype(path, size)
        except Exception as e:
            print(f"Error loading font {name}: {e}")
    
    # Try system fonts as safe fallbacks
    try:
        if "Bold" in name:
            return ImageFont.truetype("Arial Bold.ttf", size)
        return ImageFont.truetype("Arial.ttf", size)
    except:
        return ImageFont.load_default()

def draw_glow_line(draw: ImageDraw.ImageDraw, points: List[Tuple[float, float]], color: Tuple[int, int, int, int], width: int):
    """Draws a line with a glowing effect by layering semi-transparent lines."""
    if len(points) < 2:
        return
    r, g, b, a = color
    # Glow layer 1 (outer)
    draw.line(points, fill=(r, g, b, int(a * 0.15)), width=width + 6, joint="round")
    # Glow layer 2 (middle)
    draw.line(points, fill=(r, g, b, int(a * 0.4)), width=width + 2, joint="round")
    # Core layer (inner)
    draw.line(points, fill=(r, g, b, a), width=width, joint="round")

def draw_heart_icon(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, color: Tuple[int, int, int, int]):
    """Draws a mathematically symmetrical and beautiful vector heart icon centered at (cx, cy)."""
    points = []
    steps = 40
    for i in range(steps):
        t = 2 * math.pi * i / steps
        # Beautiful parametric heart formula
        hx = 16 * (math.sin(t) ** 3)
        hy = 13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)
        # Scale and project to screen coordinates (Y is inverted)
        x = cx + (hx / 16.0) * (size * 0.5)
        y = cy - (hy / 17.0) * (size * 0.5)
        points.append((x, y))
    
    draw.polygon(points, fill=color)

def format_pace(speed_kmh: float) -> str:
    """Converts speed in km/h to runner pace string (min/km, e.g. 5:30)."""
    if speed_kmh is None or speed_kmh < 0.5:
        return "--:--"
    pace_min = 60.0 / speed_kmh
    minutes = int(pace_min)
    seconds = int(round((pace_min - minutes) * 60))
    if seconds >= 60:
        minutes += 1
        seconds = 0
    return f"{minutes}:{seconds:02d}"

def project_path(path: List[List[float]], bounds: Dict[str, float], w: int, h: int, padding: int = 15) -> List[Tuple[float, float]]:
    """Projects lat/lon path to 2D canvas coordinates within bounding box width/height."""
    if not path or not bounds:
        return []
    
    min_lat = bounds['min_lat']
    max_lat = bounds['max_lat']
    min_lon = bounds['min_lon']
    max_lon = bounds['max_lon']
    
    lat_span = max_lat - min_lat
    lon_span = max_lon - min_lon
    
    if lat_span == 0: lat_span = 0.001
    if lon_span == 0: lon_span = 0.001
    
    # Correct for aspect ratio of latitude (Mercator scale factor)
    avg_lat = math.radians((min_lat + max_lat) / 2.0)
    cos_lat = math.cos(avg_lat)
    
    # Scaled dimensions
    inner_w = w - 2 * padding
    inner_h = h - 2 * padding
    
    # Find scale to fit inside inner_w, inner_h while maintaining corrected aspect ratio
    scale_x = inner_w / (lon_span * cos_lat)
    scale_y = inner_h / lat_span
    scale = min(scale_x, scale_y)
    
    # Offsets to center the map
    proj_w = lon_span * cos_lat * scale
    proj_h = lat_span * scale
    offset_x = padding + (inner_w - proj_w) / 2
    offset_y = padding + (inner_h - proj_h) / 2
    
    projected = []
    for lat, lon in path:
        # X: lon increases to the right
        x = offset_x + (lon - min_lon) * cos_lat * scale
        # Y: lat increases upward, so max_lat is at Y=0 (top)
        y = offset_y + (max_lat - lat) * scale
        projected.append((x, y))
        
    return projected

def get_theme_colors(theme: str) -> Dict[str, Tuple[int, int, int, int]]:
    """Returns RGBA color values for the selected theme."""
    if theme == 'cyberpunk':
        return {
            'accent': (0, 240, 255, 255),    # Neon Cyan
            'accent2': (255, 0, 127, 255),   # Neon Pink
            'text': (255, 255, 255, 255),    # Pure White
            'label': (0, 240, 255, 180),     # Semi-trans cyan
            'bg': (10, 15, 30, 200),         # Dark transparent navy
            'border': (0, 240, 255, 100),    # Faint cyan border
            'map_track': (255, 255, 255, 60) # Faint white track
        }
    elif theme == 'minimal':
        return {
            'accent': (255, 255, 255, 255),  # White
            'accent2': (180, 180, 180, 255), # Silver
            'text': (255, 255, 255, 255),    # Pure White
            'label': (255, 255, 255, 150),   # Light Gray/White
            'bg': (0, 0, 0, 120),            # Highly transparent black
            'border': (255, 255, 255, 40),   # Very thin white border
            'map_track': (255, 255, 255, 40) # Faint track
        }
    elif theme == 'garmin':
        return {
            'accent': (255, 59, 48, 255),     # Garmin Red
            'accent2': (52, 199, 89, 255),    # Active Green
            'text': (242, 242, 247, 255),    # Near White
            'label': (142, 142, 147, 255),   # Muted Gray
            'bg': (28, 28, 30, 210),         # System Dark Gray
            'border': (72, 72, 74, 255),     # Solid Border
            'map_track': (142, 142, 147, 80) # Gray track
        }
    else:  # 'stealth'
        return {
            'accent': (57, 255, 20, 255),    # Toxic green
            'accent2': (255, 165, 0, 255),   # Warning Orange
            'text': (240, 240, 240, 255),
            'label': (57, 255, 20, 160),
            'bg': (15, 15, 15, 220),         # Almost solid black
            'border': (57, 255, 20, 80),
            'map_track': (255, 255, 255, 50)
        }

def draw_rounded_panel(draw: ImageDraw.ImageDraw, bounds: Tuple[float, float, float, float], radius: int, bg_color: Tuple[int, int, int, int], border_color: Tuple[int, int, int, int] = None, border_width: int = 1):
    """Draws a beautiful rounded glassmorphic card panel with optional border."""
    draw.rounded_rectangle(bounds, radius=radius, fill=bg_color)
    if border_color and border_width > 0:
        draw.rounded_rectangle(bounds, radius=radius, outline=border_color, width=border_width)

def render_frame(
    time_offset: float,
    current_point: Dict[str, Any],
    all_points: List[Dict[str, Any]],
    path: List[List[float]],
    bounds: Dict[str, float],
    width: int = 1920,
    height: int = 1080,
    config: Dict[str, Any] = None
) -> Image.Image:
    """
    Renders a single frame of the overlay as a transparent RGBA PIL Image.
    """
    if config is None:
        config = {}
        
    theme = config.get('theme', 'cyberpunk')
    layout = config.get('layout', 'horizontal_bar')
    bg_opacity = config.get('bg_opacity', 0.6) # 0.0 to 1.0
    
    # Custom visibility toggles
    show_hr = config.get('show_hr', True)
    show_speed = config.get('show_speed', True)
    show_distance = config.get('show_distance', True)
    show_cadence = config.get('show_cadence', True)
    show_altitude = config.get('show_altitude', True)
    show_map = config.get('show_map', True)
    show_time = config.get('show_time', True)
    show_elapsed = config.get('show_elapsed', True)
    show_ms = config.get('show_ms', True)
    
    # Speed Unit and Custom labels
    speed_unit = config.get('speed_unit', 'kmh') # 'kmh' or 'minkm'
    
    label_hr = config.get('label_hr', 'HEART RATE')
    label_speed_default = 'PACE' if speed_unit == 'minkm' else 'SPEED'
    label_speed = config.get('label_speed', label_speed_default)
    label_distance = config.get('label_distance', 'DISTANCE')
    label_cadence = config.get('label_cadence', 'CADENCE')
    label_altitude = config.get('label_altitude', 'ELEVATION')
    label_elapsed = config.get('label_elapsed', 'ELAPSED TIME')
    label_clock = config.get('label_clock', 'CLOCK')
    
    # Custom coordinates for widgets layout
    pos_hr_x = int(config.get('pos_hr_x', 50))
    pos_hr_y = int(config.get('pos_hr_y', 50))
    pos_speed_x = int(config.get('pos_speed_x', 50))
    pos_speed_y = int(config.get('pos_speed_y', 850))
    pos_map_x = int(config.get('pos_map_x', 1530))
    pos_map_y = int(config.get('pos_map_y', 50))
    pos_time_x = int(config.get('pos_time_x', 1570))
    pos_time_y = int(config.get('pos_time_y', 930))
    
    # Load colors
    colors = get_theme_colors(theme)
    # Apply custom opacity to panel bg
    bg_r, bg_g, bg_b, _ = colors['bg']
    panel_bg = (bg_r, bg_g, bg_b, int(bg_opacity * 255))
    
    # Create master blank image (completely transparent)
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.ImageDraw(img)
    
    # Helper to calculate elapsed time string
    hours = int(time_offset // 3600)
    minutes = int((time_offset % 3600) // 60)
    seconds = int(time_offset % 60)
    
    if show_ms:
        milliseconds = int((time_offset % 1) * 1000)
        elapsed_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}" if hours > 0 else f"{minutes:02d}:{seconds:02d}.{milliseconds:03d}"
    else:
        elapsed_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours > 0 else f"{minutes:02d}:{seconds:02d}"
    
    # Helper to calculate watch time string
    watch_time_str = "00:00:00"
    if current_point and current_point.get('timestamp'):
        try:
            # ISO timestamp string to datetime object
            dt = datetime.datetime.fromisoformat(current_point['timestamp'].replace('Z', ''))
            # Convert to local timezone dynamically using astimezone()
            dt_local = dt.replace(tzinfo=datetime.timezone.utc).astimezone()
            # Format time beautifully
            if show_ms:
                watch_time_str = dt_local.strftime("%H:%M:%S") + f".{int(dt_local.microsecond / 1000):03d}"
            else:
                watch_time_str = dt_local.strftime("%H:%M:%S")
        except:
            pass
 
    # Extract current stats
    hr_val = int(current_point.get('hr', 0)) if current_point.get('hr') is not None else 0
    speed_val = current_point.get('speed', 0.0)
    distance_val = (current_point.get('distance', 0.0) or 0.0) / 1000.0 # to km
    cadence_val = int(current_point.get('cadence', 0)) if current_point.get('cadence') is not None else 0
    altitude_val = current_point.get('altitude', 0.0)
    
    # ----------------------------------------------------
    # RENDER MAP PATH DATA IN ADVANCE (Needed for Widget & Horizontal layouts)
    # ----------------------------------------------------
    # We find what portion of the path is already completed
    completed_index = 0
    for idx, pt in enumerate(all_points):
        if pt['time_offset'] <= time_offset:
            completed_index = idx
        else:
            break
            
    # Draw fonts setup
    font_bold = get_font('Montserrat-Bold.ttf', 30)
    font_semibold = get_font('Montserrat-SemiBold.ttf', 20)
    font_regular = get_font('Montserrat-Regular.ttf', 14)
    font_small_semibold = get_font('Montserrat-SemiBold.ttf', 15)
    font_mono_large = get_font('ShareTechMono-Regular.ttf', 44)
    font_mono_small = get_font('ShareTechMono-Regular.ttf', 22)
 
    if layout == 'horizontal_bar':
        # --- HORIZONTAL BAR LAYOUT (Centered at the bottom) ---
        bar_w, bar_h = 1600, 120
        bar_x = (width - bar_w) // 2
        bar_y = height - bar_h - 40 # 40px off bottom
        
        # Draw main bar glass panel
        draw_rounded_panel(draw, (bar_x, bar_y, bar_x + bar_w, bar_y + bar_h), 20, panel_bg, colors['border'], border_width=2)
        
        # Divide horizontal bar into 5 active columns
        cols = []
        if show_time or show_elapsed: cols.append('time')
        if show_hr and hr_val > 0: cols.append('hr')
        if show_speed: cols.append('speed')
        if show_distance: cols.append('distance')
        if show_cadence or show_altitude: cols.append('stats')
        if show_map and path: cols.append('map')
        
        num_cols = len(cols)
        col_w = bar_w / max(num_cols, 1)
        
        for i, col in enumerate(cols):
            cx = bar_x + i * col_w + col_w / 2
            cy = bar_y + bar_h / 2
            
            # Draw dividers
            if i > 0:
                div_x = bar_x + i * col_w
                draw.line((div_x, bar_y + 20, div_x, bar_y + bar_h - 20), fill=colors['border'], width=1)
                
            if col == 'time':
                label_combined = f"{label_elapsed} / {label_clock}" if (show_time and show_elapsed) else (label_elapsed if show_elapsed else label_clock)
                draw.text((cx, cy - 20), label_combined, fill=colors['label'], font=font_small_semibold, anchor="mm")
                draw.text((cx, cy + 15), elapsed_str, fill=colors['text'], font=font_mono_large, anchor="mm")
                if show_time:
                    # Overlay minor clock at the top left of widget
                    draw.text((cx, cy - 43), watch_time_str, fill=colors['accent2'], font=font_mono_small, anchor="mm")
                    
            elif col == 'hr':
                # Show Heart Rate + pulsating icon
                pulse_scale = 1.0 + 0.1 * math.sin(2 * math.pi * time_offset * (hr_val / 60.0))
                draw_heart_icon(draw, cx - 65, cy + 8, 30 * pulse_scale, colors['accent2'])
                
                draw.text((cx + 15, cy - 20), label_hr, fill=colors['label'], font=font_small_semibold, anchor="mm")
                draw.text((cx + 15, cy + 15), f"{hr_val}", fill=colors['text'], font=font_mono_large, anchor="mm")
                draw.text((cx + 75, cy + 20), "bpm", fill=colors['label'], font=font_mono_small, anchor="mm")
                
            elif col == 'speed':
                draw.text((cx, cy - 20), label_speed, fill=colors['label'], font=font_small_semibold, anchor="mm")
                if speed_unit == 'minkm':
                    pace_str = format_pace(speed_val)
                    draw.text((cx - 10, cy + 15), pace_str, fill=colors['text'], font=font_mono_large, anchor="mm")
                    unit_x_offset = 55 if len(pace_str) <= 5 else 70
                    draw.text((cx + unit_x_offset, cy + 20), "min/km", fill=colors['label'], font=font_mono_small, anchor="mm")
                else:
                    draw.text((cx - 10, cy + 15), f"{speed_val:.1f}", fill=colors['text'], font=font_mono_large, anchor="mm")
                    draw.text((cx + 55, cy + 20), "km/h", fill=colors['label'], font=font_mono_small, anchor="mm")
                
            elif col == 'distance':
                draw.text((cx, cy - 20), label_distance, fill=colors['label'], font=font_small_semibold, anchor="mm")
                draw.text((cx - 10, cy + 15), f"{distance_val:.2f}", fill=colors['text'], font=font_mono_large, anchor="mm")
                draw.text((cx + 60, cy + 20), "km", fill=colors['label'], font=font_mono_small, anchor="mm")
                
            elif col == 'stats':
                draw.text((cx, cy - 30), f"{label_cadence} / {label_altitude}", fill=colors['label'], font=font_small_semibold, anchor="mm")
                draw.text((cx, cy + 8), f"{cadence_val} rpm", fill=colors['text'], font=font_mono_small, anchor="mm")
                draw.text((cx, cy + 32), f"{altitude_val:.0f} m", fill=colors['accent2'], font=font_mono_small, anchor="mm")
                
            elif col == 'map':
                # Draw Mini Map directly inside this column!
                map_w = int(col_w - 40)
                map_h = int(bar_h - 20)
                map_x = int(cx - map_w / 2)
                map_y = int(cy - map_h / 2)
                
                # Bounding box for mapping
                if bounds:
                    map_bounds = {
                        'min_lat': bounds['min_lat'],
                        'max_lat': bounds['max_lat'],
                        'min_lon': bounds['min_lon'],
                        'max_lon': bounds['max_lon']
                    }
                    proj = project_path(path, map_bounds, map_w, map_h, padding=8)
                else:
                    proj = []
                
                if proj:
                    completed_proj = proj[:completed_index + 1]
                    # Draw cursor dot
                    cur_x, cur_y = proj[min(completed_index, len(proj) - 1)]
                    cur_x += map_x
                    cur_y += map_y
                    # Adjust all project coordinates by map offset
                    offset_proj = [(px + map_x, py + map_y) for px, py in proj]
                    # Clear region inside widget, draw on it
                    map_mask = Image.new('RGBA', (width, height), (0,0,0,0))
                    m_draw = ImageDraw.ImageDraw(map_mask)
                    m_draw.line(offset_proj, fill=colors['map_track'], width=3, joint="round")
                    if len(completed_proj) >= 2:
                        offset_comp_proj = [(px + map_x, py + map_y) for px, py in completed_proj]
                        draw_glow_line(m_draw, offset_comp_proj, colors['accent'], width=3)
                    
                    # Pulse target marker
                    pulse_r = 6 + 2 * math.sin(time_offset * 6)
                    m_draw.ellipse((cur_x - pulse_r, cur_y - pulse_r, cur_x + pulse_r, cur_y + pulse_r), fill=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 120))
                    m_draw.ellipse((cur_x - 3, cur_y - 3, cur_x + 3, cur_y + 3), fill=colors['text'])
                    
                    # Composite map mask onto primary
                    img = Image.alpha_composite(img, map_mask)
                    draw = ImageDraw.ImageDraw(img)
 
    elif layout == 'vertical_sidebar':
        # --- VERTICAL SIDEBAR LAYOUT (Left Side) ---
        side_w, side_h = 320, 900
        side_x = 40
        side_y = (height - side_h) // 2
        
        # Draw sidebar glass panel
        draw_rounded_panel(draw, (side_x, side_y, side_x + side_w, side_y + side_h), 25, panel_bg, colors['border'], border_width=2)
        
        # Add Header
        draw.text((side_x + 30, side_y + 40), "FITNESS OVERLAY", fill=colors['accent'], font=font_bold)
        draw.line((side_x + 30, side_y + 90, side_x + side_w - 30, side_y + 90), fill=colors['border'], width=1)
        
        # Vertical Stack
        y_cursor = side_y + 110
        item_h = 80
        
        def draw_sidebar_widget(label, val_str, unit, icon_fn=None, color_accent=colors['accent']):
            nonlocal y_cursor
            # Label
            draw.text((side_x + 30, y_cursor), label.upper(), fill=colors['label'], font=font_small_semibold)
            # Value
            val_x = side_x + 30
            if icon_fn:
                icon_fn(val_x, y_cursor + 20)
                val_x += 35
                
            draw.text((val_x, y_cursor + 24), val_str, fill=colors['text'], font=font_mono_large)
            
            # Unit
            text_bbox = draw.textbbox((val_x, y_cursor + 24), val_str, font=font_mono_large)
            unit_x = text_bbox[2] + 6
            draw.text((unit_x, y_cursor + 38), unit, fill=colors['label'], font=font_mono_small)
            
            y_cursor += item_h + 10
            
        if show_elapsed:
            draw.text((side_x + 30, y_cursor), label_elapsed.upper(), fill=colors['label'], font=font_small_semibold)
            draw.text((side_x + 30, y_cursor + 24), elapsed_str, fill=colors['text'], font=font_mono_large)
            y_cursor += item_h + 10
            
        if show_time:
            draw.text((side_x + 30, y_cursor), label_clock.upper(), fill=colors['label'], font=font_small_semibold)
            draw.text((side_x + 30, y_cursor + 24), watch_time_str, fill=colors['accent2'], font=font_mono_large)
            y_cursor += item_h + 10
            
        if show_hr and hr_val > 0:
            def draw_hr_heart(x, y):
                pulse_scale = 1.0 + 0.1 * math.sin(2 * math.pi * time_offset * (hr_val / 60.0))
                draw_heart_icon(draw, x + 12, y + 10, 24 * pulse_scale, colors['accent2'])
            draw_sidebar_widget(label_hr, f"{hr_val}", "bpm", icon_fn=draw_hr_heart)
            
        if show_speed:
            if speed_unit == 'minkm':
                draw_sidebar_widget(label_speed, format_pace(speed_val), "min/km")
            else:
                draw_sidebar_widget(label_speed, f"{speed_val:.1f}", "km/h")
            
        if show_distance:
            draw_sidebar_widget(label_distance, f"{distance_val:.2f}", "km")
            
        if show_cadence:
            draw_sidebar_widget(label_cadence, f"{cadence_val}", "rpm")
            
        if show_altitude:
            draw_sidebar_widget(label_altitude, f"{altitude_val:.0f}", "m", color_accent=colors['accent2'])
            
        # Draw map at the bottom of the sidebar if enabled
        if show_map and path:
            map_w = side_w - 60
            map_h = side_y + side_h - y_cursor - 40
            if map_h > 100: # only if space permits
                map_x = side_x + 30
                map_y = y_cursor
                
                # Draw rounded container for map
                draw_rounded_panel(draw, (map_x, map_y, map_x + map_w, map_y + map_h), 15, (0, 0, 0, 80), colors['border'], border_width=1)
                
                proj = project_path(path, bounds, map_w, map_h, padding=12)
                if proj:
                    # Draw inside mask to crop
                    map_mask = Image.new('RGBA', (width, height), (0,0,0,0))
                    m_draw = ImageDraw.ImageDraw(map_mask)
                    
                    offset_proj = [(px + map_x, py + map_y) for px, py in proj]
                    m_draw.line(offset_proj, fill=colors['map_track'], width=3, joint="round")
                    
                    completed_proj = proj[:completed_index + 1]
                    if len(completed_proj) >= 2:
                        offset_comp_proj = [(px + map_x, py + map_y) for px, py in completed_proj]
                        draw_glow_line(m_draw, offset_comp_proj, colors['accent'], width=3)
                        
                    cur_x, cur_y = proj[min(completed_index, len(proj) - 1)]
                    cur_x += map_x
                    cur_y += map_y
                    
                    pulse_r = 6 + 2 * math.sin(time_offset * 6)
                    m_draw.ellipse((cur_x - pulse_r, cur_y - pulse_r, cur_x + pulse_r, cur_y + pulse_r), fill=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 120))
                    m_draw.ellipse((cur_x - 3, cur_y - 3, cur_x + 3, cur_y + 3), fill=colors['text'])
                    
                    img = Image.alpha_composite(img, map_mask)
                    draw = ImageDraw.ImageDraw(img)
 
    else:
        # --- FLOATING WIDGETS LAYOUT ---
        
        # 1. Heart Rate Widget
        if show_hr and hr_val > 0:
            w_w, w_h = 240, 80
            wx, wy = pos_hr_x, pos_hr_y
            draw_rounded_panel(draw, (wx, wy, wx + w_w, wy + w_h), 15, panel_bg, colors['border'], border_width=2)
            # Pulse Heart
            pulse_scale = 1.0 + 0.1 * math.sin(2 * math.pi * time_offset * (hr_val / 60.0))
            draw_heart_icon(draw, wx + 30, wy + w_h / 2, 28 * pulse_scale, colors['accent2'])
            # Text
            draw.text((wx + 65, wy + 12), label_hr, fill=colors['label'], font=font_small_semibold)
            draw.text((wx + 65, wy + 32), f"{hr_val}", fill=colors['text'], font=font_mono_large)
            draw.text((wx + 145, wy + 42), "bpm", fill=colors['label'], font=font_mono_small)
            
        # 2. Speed & Distance Widget (Visual overlaps fixed)
        if show_speed or show_distance:
            w_w, w_h = 280, 160
            wx, wy = pos_speed_x, pos_speed_y
            draw_rounded_panel(draw, (wx, wy, wx + w_w, wy + w_h), 20, panel_bg, colors['border'], border_width=2)
            
            if show_speed:
                draw.text((wx + 20, wy + 12), label_speed, fill=colors['label'], font=font_small_semibold)
                if speed_unit == 'minkm':
                    pace_str = format_pace(speed_val)
                    draw.text((wx + 20, wy + 28), pace_str, fill=colors['text'], font=font_mono_large)
                    unit_x_offset = 100 if len(pace_str) <= 5 else 120
                    draw.text((wx + unit_x_offset, wy + 38), "min/km", fill=colors['label'], font=font_mono_small)
                else:
                    draw.text((wx + 20, wy + 28), f"{speed_val:.1f}", fill=colors['text'], font=font_mono_large)
                    draw.text((wx + 105, wy + 38), "km/h", fill=colors['label'], font=font_mono_small)
                
            if show_distance:
                # Adjust vertical offset to avoid overlap
                offset_dist_y = 12 if not show_speed else 85
                offset_val_y = 28 if not show_speed else 112
                
                if show_speed:
                    draw.line((wx + 20, wy + 80, wx + w_w - 20, wy + 80), fill=colors['border'], width=1)
                
                draw.text((wx + 20, wy + offset_dist_y), label_distance, fill=colors['label'], font=font_small_semibold)
                draw.text((wx + 20, wy + offset_val_y), f"{distance_val:.2f}", fill=colors['text'], font=font_mono_small)
                
                # Dynamic unit distance offset
                val_str = f"{distance_val:.2f}"
                text_bbox = draw.textbbox((wx + 20, wy + offset_val_y), val_str, font=font_mono_small)
                dist_unit_x = text_bbox[2] + 6
                draw.text((dist_unit_x, wy + offset_val_y), "km", fill=colors['label'], font=font_mono_small)
                
                # Show Cadence/Altitude inline
                if show_cadence and cadence_val > 0:
                    draw.text((wx + 160, wy + offset_val_y), f"{cadence_val} rpm", fill=colors['accent'], font=font_mono_small)
                elif show_altitude:
                    draw.text((wx + 160, wy + offset_val_y), f"{altitude_val:.0f} m", fill=colors['accent2'], font=font_mono_small)
 
        # 3. Route Map Widget
        if show_map and path:
            w_w, w_h = 300, 300
            wx, wy = pos_map_x, pos_map_y
            draw_rounded_panel(draw, (wx, wy, wx + w_w, wy + w_h), 20, panel_bg, colors['border'], border_width=2)
            
            draw.text((wx + 20, wy + 15), "ROUTE TRACK", fill=colors['label'], font=font_small_semibold)
            
            # Map inner box
            map_w, map_h = w_w - 40, w_h - 60
            map_x, map_y = wx + 20, wy + 45
            
            proj = project_path(path, bounds, map_w, map_h, padding=12)
            if proj:
                map_mask = Image.new('RGBA', (width, height), (0,0,0,0))
                m_draw = ImageDraw.ImageDraw(map_mask)
                
                offset_proj = [(px + map_x, py + map_y) for px, py in proj]
                m_draw.line(offset_proj, fill=colors['map_track'], width=3, joint="round")
                
                completed_proj = proj[:completed_index + 1]
                if len(completed_proj) >= 2:
                    offset_comp_proj = [(px + map_x, py + map_y) for px, py in completed_proj]
                    draw_glow_line(m_draw, offset_comp_proj, colors['accent'], width=3)
                    
                cur_x, cur_y = proj[min(completed_index, len(proj) - 1)]
                cur_x += map_x
                cur_y += map_y
                
                pulse_r = 6 + 2 * math.sin(time_offset * 6)
                m_draw.ellipse((cur_x - pulse_r, cur_y - pulse_r, cur_x + pulse_r, cur_y + pulse_r), fill=(colors['accent'][0], colors['accent'][1], colors['accent'][2], 120))
                m_draw.ellipse((cur_x - 3, cur_y - 3, cur_x + 3, cur_y + 3), fill=colors['text'])
                
                img = Image.alpha_composite(img, map_mask)
                draw = ImageDraw.ImageDraw(img)
 
        # 4. Time Widget (Visual overlaps fixed)
        if show_time or show_elapsed:
            if show_elapsed and show_time:
                w_w, w_h = 280, 120
            else:
                w_w, w_h = 260, 80
            wx, wy = pos_time_x, pos_time_y
            draw_rounded_panel(draw, (wx, wy, wx + w_w, wy + w_h), 15, panel_bg, colors['border'], border_width=2)
            
            if show_elapsed and show_time:
                # Draw separate rows to avoid label and clock overlap completely
                draw.text((wx + 20, wy + 12), label_elapsed, fill=colors['label'], font=font_small_semibold)
                draw.text((wx + 20, wy + 28), elapsed_str, fill=colors['text'], font=font_mono_large)
                
                draw.line((wx + 20, wy + 76, wx + w_w - 20, wy + 76), fill=colors['border'], width=1)
                
                draw.text((wx + 20, wy + 88), label_clock, fill=colors['label'], font=font_small_semibold)
                draw.text((wx + 130, wy + 85), watch_time_str, fill=colors['accent2'], font=font_mono_small)
            else:
                if show_elapsed:
                    draw.text((wx + 20, wy + 15), label_elapsed, fill=colors['label'], font=font_small_semibold)
                    draw.text((wx + 20, wy + 32), elapsed_str, fill=colors['text'], font=font_mono_large)
                
                if show_time:
                    draw.text((wx + 20, wy + 15), label_clock, fill=colors['label'], font=font_small_semibold)
                    draw.text((wx + 20, wy + 32), watch_time_str, fill=colors['text'], font=font_mono_large)
                
    return img
