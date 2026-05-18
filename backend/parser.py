import os
import datetime
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Tuple
import fitparse
import gpxpy
import numpy as np

def semicircles_to_degrees(semicircles: float) -> float:
    if semicircles is None:
        return None
    # If the coordinate is already in degree range (-180 to 180), return it directly.
    # Semicircles are huge integers (e.g. millions/billions).
    if abs(semicircles) <= 180.0:
        return float(semicircles)
    return float(semicircles * (180.0 / 2**31))

def parse_fit_file(filepath: str) -> List[Dict[str, Any]]:
    """
    Parses a Garmin/Suunto .FIT file and returns a sorted list of data points.
    Highly robust against custom field names and encoding errors.
    """
    try:
        fitfile = fitparse.FitFile(filepath)
    except Exception as e:
        print(f"Error opening FIT file {filepath}: {e}")
        return []
        
    raw_points = []
    
    try:
        messages = list(fitfile.get_messages('record'))
    except Exception as e:
        print(f"Error reading record messages: {e}")
        return []
        
    for record in messages:
        data = {}
        try:
            for field in record:
                if field.name and field.value is not None:
                    data[field.name] = field.value
        except Exception as field_err:
            # Skip corrupted field/record parts
            continue
        
        timestamp = data.get('timestamp')
        if not timestamp:
            continue
            
        # Convert timestamp to naive UTC datetime
        if timestamp.tzinfo is not None:
            timestamp = timestamp.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            
        # Convert lat/lon semicircles to degrees, checking all alternative keys
        raw_lat = data.get('position_lat')
        if raw_lat is None: raw_lat = data.get('enhanced_position_lat')
        if raw_lat is None: raw_lat = data.get('lat')
        if raw_lat is None: raw_lat = data.get('latitude')
        
        raw_lon = data.get('position_long')
        if raw_lon is None: raw_lon = data.get('enhanced_position_long')
        if raw_lon is None: raw_lon = data.get('lon')
        if raw_lon is None: raw_lon = data.get('longitude')
        
        lat = semicircles_to_degrees(raw_lat)
        lon = semicircles_to_degrees(raw_lon)
            
        # Heart rate alternative keys
        hr = data.get('heart_rate')
        if hr is None: hr = data.get('heartrate')
        if hr is None: hr = data.get('hr')
        if hr is None: hr = data.get('pulse')
        if hr is not None:
            try: hr = int(hr)
            except: hr = None
        
        # Speed: FIT speed is in m/s, convert to km/h
        speed_ms = data.get('enhanced_speed')
        if speed_ms is None: speed_ms = data.get('speed')
        if speed_ms is None: speed_ms = data.get('velocity')
        
        speed_kmh = float(speed_ms * 3.6) if speed_ms is not None else None
        
        # Distance alternative keys
        distance = data.get('distance')
        if distance is None: distance = data.get('cumulative_distance')
        if distance is None: distance = data.get('dist')
        if distance is not None:
            try: distance = float(distance)
            except: distance = None
        
        # Altitude alternative keys
        altitude = data.get('enhanced_altitude')
        if altitude is None: altitude = data.get('altitude')
        if altitude is None: altitude = data.get('elevation')
        if altitude is None: altitude = data.get('height')
        if altitude is not None:
            try: altitude = float(altitude)
            except: altitude = None
            
        # Cadence alternative keys
        cadence = data.get('cadence')
        if cadence is None: cadence = data.get('rpm')
        if cadence is None: cadence = data.get('running_cadence')
        if cadence is not None:
            try: cadence = int(cadence)
            except: cadence = None
        
        raw_points.append({
            'timestamp': timestamp,
            'lat': lat,
            'lon': lon,
            'hr': hr,
            'speed': speed_kmh,
            'distance': distance,
            'altitude': altitude,
            'cadence': cadence
        })
        
    # Sort points by timestamp just in case
    raw_points.sort(key=lambda x: x['timestamp'])
    return raw_points

def parse_gpx_file(filepath: str) -> List[Dict[str, Any]]:
    """
    Parses a GPX file and returns a sorted list of data points.
    Highly robust against nested XML extensions from Garmin, Suunto, Strava, and others.
    """
    raw_points = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            gpx = gpxpy.parse(f)
    except Exception as e:
        print(f"Error opening/parsing GPX file {filepath}: {e}")
        return []
        
    for track in gpx.tracks:
        for segment in track.segments:
            for point in segment.points:
                timestamp = point.time
                if not timestamp:
                    continue
                
                # Make timezone naive consistent (convert to UTC)
                if timestamp.tzinfo is not None:
                    timestamp = timestamp.astimezone(datetime.timezone.utc).replace(tzinfo=None)
                
                lat = point.latitude
                lon = point.longitude
                altitude = point.elevation
                
                hr = None
                cadence = None
                speed_kmh = None
                
                # Recursive extension crawler to find heart rate, cadence, or speed inside XML nodes
                if point.extensions:
                    for ext in point.extensions:
                        for child in ext.iter():
                            tag_lower = child.tag.lower()
                            if tag_lower.endswith('hr') or tag_lower.endswith('heartrate') or 'heart_rate' in tag_lower or 'heartrate' in tag_lower:
                                try: hr = int(child.text)
                                except: pass
                            elif tag_lower.endswith('cad') or tag_lower.endswith('cadence') or 'cadence' in tag_lower:
                                try: cadence = int(child.text)
                                except: pass
                            elif tag_lower.endswith('speed') or 'speed' in tag_lower:
                                try: speed_kmh = float(child.text) * 3.6 # convert m/s to km/h
                                except: pass
                                
                # Use standard point speed if extension speed was missing
                if speed_kmh is None and point.speed is not None:
                    speed_kmh = float(point.speed * 3.6)
                
                raw_points.append({
                    'timestamp': timestamp,
                    'lat': lat,
                    'lon': lon,
                    'hr': hr,
                    'speed': speed_kmh,
                    'distance': None, # Calculated in standard pipeline
                    'altitude': altitude,
                    'cadence': cadence
                })
                
    raw_points.sort(key=lambda x: x['timestamp'])
    return raw_points

def parse_tcx_file(filepath: str) -> List[Dict[str, Any]]:
    """
    Parses a TCX (Training Center XML) file, widely exported by Suunto, Garmin, Polar, Wahoo.
    Extremely robust against XML namespaces and schemas.
    """
    raw_points = []
    
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
    except Exception as e:
        print(f"Error parsing TCX XML: {e}")
        return []
        
    def strip_ns(tag: str) -> str:
        if '}' in tag:
            return tag.split('}', 1)[1]
        return tag
        
    for elem in root.iter():
        tag_name = strip_ns(elem.tag)
        if tag_name == 'Trackpoint':
            timestamp = None
            lat = None
            lon = None
            altitude = None
            distance = None
            hr = None
            cadence = None
            speed = None
            
            for child in elem:
                c_tag = strip_ns(child.tag)
                if c_tag == 'Time':
                    timestamp_str = child.text
                    if timestamp_str:
                        try:
                            # Standard ISO format parsing
                            timestamp_str = timestamp_str.replace('Z', '')
                            if '.' in timestamp_str:
                                timestamp = datetime.datetime.strptime(timestamp_str, "%Y-%m-%dT%H:%M:%S.%f")
                            else:
                                timestamp = datetime.datetime.strptime(timestamp_str, "%Y-%m-%dT%H:%M:%S")
                        except:
                            try:
                                timestamp = datetime.datetime.fromisoformat(timestamp_str)
                            except:
                                pass
                elif c_tag == 'Position':
                    for pos_child in child:
                        pos_tag = strip_ns(pos_child.tag)
                        if pos_tag == 'LatitudeDegrees':
                            try: lat = float(pos_child.text)
                            except: pass
                        elif pos_tag == 'LongitudeDegrees':
                            try: lon = float(pos_child.text)
                            except: pass
                elif c_tag == 'AltitudeMeters':
                    try: altitude = float(child.text)
                    except: pass
                elif c_tag == 'DistanceMeters':
                    try: distance = float(child.text)
                    except: pass
                elif c_tag == 'HeartRateBpm':
                    for hr_child in child:
                        if strip_ns(hr_child.tag) == 'Value':
                            try: hr = int(hr_child.text)
                            except: pass
                elif c_tag == 'Cadence':
                    try: cadence = int(child.text)
                    except: pass
                elif c_tag == 'Extensions':
                    # Parse Speed/Cadence from nested extension tags
                    for ext_child in child.iter():
                        ext_tag = strip_ns(ext_child.tag)
                        if ext_tag == 'Speed':
                            try: speed = float(ext_child.text) * 3.6
                            except: pass
                        elif ext_tag == 'RunCadence' or ext_tag == 'Cadence':
                            try: cadence = int(ext_child.text)
                            except: pass
                            
            if timestamp:
                # Convert timezone if needed
                if timestamp.tzinfo is not None:
                    timestamp = timestamp.astimezone(datetime.timezone.utc).replace(tzinfo=None)
                    
                raw_points.append({
                    'timestamp': timestamp,
                    'lat': lat,
                    'lon': lon,
                    'hr': hr,
                    'speed': speed,
                    'distance': distance,
                    'altitude': altitude,
                    'cadence': cadence
                })
                
    raw_points.sort(key=lambda x: x['timestamp'])
    return raw_points


def process_and_interpolate_activity(raw_points: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Processes raw points, fills in missing values (e.g. distance, speed) via calculations,
    and returns a clean, fully interpolated activity dictionary.
    """
    if not raw_points:
        return {}
        
    start_time = raw_points[0]['timestamp']
    end_time = raw_points[-1]['timestamp']
    duration_seconds = (end_time - start_time).total_seconds()
    
    # Calculate cumulative distance and speed if missing
    cumulative_dist = 0.0
    processed_points = []
    
    for i, pt in enumerate(raw_points):
        offset = (pt['timestamp'] - start_time).total_seconds()
        
        # Initialize distance for the first point
        if i == 0:
            if pt['distance'] is None:
                pt['distance'] = 0.0
            cumulative_dist = pt['distance']
            
        # Calculate distance from lat/lon differences if FIT distance missing or it is GPX
        elif i > 0 and (pt['distance'] is None or pt['distance'] == 0):
            prev_pt = processed_points[-1]
            if pt['lat'] is not None and pt['lon'] is not None and prev_pt['lat'] is not None and prev_pt['lon'] is not None:
                # Haversine distance
                lat1, lon1 = np.radians(prev_pt['lat']), np.radians(prev_pt['lon'])
                lat2, lon2 = np.radians(pt['lat']), np.radians(pt['lon'])
                dlat = lat2 - lat1
                dlon = lon2 - lon1
                a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
                c = 2 * np.arcsin(np.sqrt(a))
                r = 6371000 # Radius of earth in meters
                cumulative_dist += c * r
            else:
                # Fallback to the previous point's distance
                cumulative_dist = prev_pt['distance'] if prev_pt['distance'] is not None else 0.0
            pt['distance'] = cumulative_dist
        elif pt['distance'] is not None:
            cumulative_dist = pt['distance']
        else:
            pt['distance'] = cumulative_dist
            
        # Calculate speed from distance/time difference if missing
        if pt['speed'] is None:
            if i > 0:
                prev_pt = processed_points[-1]
                dt = offset - prev_pt['time_offset']
                
                dist_now = pt['distance'] if pt['distance'] is not None else 0.0
                dist_prev = prev_pt['distance'] if prev_pt['distance'] is not None else 0.0
                dd = dist_now - dist_prev
                
                if dt > 0 and dd >= 0:
                    pt['speed'] = (dd / dt) * 3.6 # m/s to km/h
                else:
                    pt['speed'] = prev_pt['speed'] if prev_pt['speed'] is not None else 0.0
            else:
                pt['speed'] = 0.0
                
        processed_points.append({
            'time_offset': offset,
            'timestamp': pt['timestamp'].isoformat() + 'Z',
            'lat': pt['lat'],
            'lon': pt['lon'],
            'hr': pt['hr'],
            'speed': pt['speed'],
            'distance': pt['distance'],
            'altitude': pt['altitude'],
            'cadence': pt['cadence']
        })
        
    # Forward fill / backward fill missing values (like hr, cadence, lat, lon) to make interpolation safer
    # 1. Heart rate
    last_valid_hr = None
    for pt in processed_points:
        if pt['hr'] is not None:
            last_valid_hr = pt['hr']
        else:
            pt['hr'] = last_valid_hr
    if last_valid_hr is None: # standard fallback
        for pt in processed_points: pt['hr'] = 120
    else:
        # backward fill any leading None
        for pt in processed_points:
            if pt['hr'] is None:
                pt['hr'] = last_valid_hr
            else:
                break
                
    # 2. Cadence
    last_valid_cad = None
    for pt in processed_points:
        if pt['cadence'] is not None:
            last_valid_cad = pt['cadence']
        else:
            pt['cadence'] = last_valid_cad
    if last_valid_cad is None:
        for pt in processed_points: pt['cadence'] = 0
    else:
        for pt in processed_points:
            if pt['cadence'] is None:
                pt['cadence'] = last_valid_cad
            else:
                break
                
    # 3. Altitude
    last_valid_alt = None
    for pt in processed_points:
        if pt['altitude'] is not None:
            last_valid_alt = pt['altitude']
        else:
            pt['altitude'] = last_valid_alt
    if last_valid_alt is None:
        for pt in processed_points: pt['altitude'] = 0.0
    else:
        for pt in processed_points:
            if pt['altitude'] is None:
                pt['altitude'] = last_valid_alt
            else:
                break
                
    # Calculate some summary stats
    hrs = [p['hr'] for p in processed_points if p['hr'] is not None]
    speeds = [p['speed'] for p in processed_points if p['speed'] is not None]
    
    stats = {
        'start_time': start_time.isoformat() + 'Z',
        'end_time': end_time.isoformat() + 'Z',
        'duration_seconds': duration_seconds,
        'distance_meters': cumulative_dist if processed_points else 0.0,
        'max_hr': int(np.max(hrs)) if hrs else 0,
        'avg_hr': int(np.mean(hrs)) if hrs else 0,
        'max_speed': float(np.max(speeds)) if speeds else 0.0,
        'avg_speed': float(np.mean(speeds)) if speeds else 0.0,
    }
    
    # Extract route path
    path = []
    for pt in processed_points:
        if pt['lat'] is not None and pt['lon'] is not None:
            path.append([pt['lat'], pt['lon']])
            
    stats['has_route'] = len(path) > 0
    stats['bounds'] = None
    if path:
        lats = [p[0] for p in path]
        lons = [p[1] for p in path]
        stats['bounds'] = {
            'min_lat': float(min(lats)),
            'max_lat': float(max(lats)),
            'min_lon': float(min(lons)),
            'max_lon': float(max(lons))
        }
    
    return {
        'points': processed_points,
        'stats': stats,
        'path': path
    }

def interpolate_at_offset(points: List[Dict[str, Any]], offset: float) -> Dict[str, Any]:
    """
    Interpolates activity metrics at a specific seconds offset from the start.
    Uses binary search for high efficiency.
    """
    if not points:
        return {}
        
    # Boundary cases
    if offset <= points[0]['time_offset']:
        return points[0]
    if offset >= points[-1]['time_offset']:
        return points[-1]
        
    # Binary search
    low = 0
    high = len(points) - 1
    
    while low <= high:
        mid = (low + high) // 2
        mid_time = points[mid]['time_offset']
        
        if mid_time == offset:
            return points[mid]
        elif mid_time < offset:
            low = mid + 1
        else:
            high = mid - 1
            
    # When loop finishes, points[high] is before offset, points[low] is after
    p1 = points[high]
    p2 = points[low]
    
    dt = p2['time_offset'] - p1['time_offset']
    if dt <= 0:
        return p1
        
    alpha = (offset - p1['time_offset']) / dt
    
    # Linear interpolation function
    def interp(v1, v2):
        if v1 is None or v2 is None:
            return v1 if v1 is not None else v2
        return float(v1 + alpha * (v2 - v1))
        
    # Interpolate lat/lon separately to ensure correctness
    lat = interp(p1['lat'], p2['lat'])
    lon = interp(p1['lon'], p2['lon'])
    hr = interp(p1['hr'], p2['hr'])
    speed = interp(p1['speed'], p2['speed'])
    distance = interp(p1['distance'], p2['distance'])
    altitude = interp(p1['altitude'], p2['altitude'])
    cadence = interp(p1['cadence'], p2['cadence'])
    
    # Calculate real-time timestamp
    t1 = datetime.datetime.fromisoformat(p1['timestamp'].replace('Z', ''))
    t2 = datetime.datetime.fromisoformat(p2['timestamp'].replace('Z', ''))
    delta_t = (t2 - t1).total_seconds()
    interpolated_time = t1 + datetime.timedelta(seconds=alpha * delta_t)
    
    return {
        'time_offset': offset,
        'timestamp': interpolated_time.isoformat() + 'Z',
        'lat': lat,
        'lon': lon,
        'hr': hr,
        'speed': speed,
        'distance': distance,
        'altitude': altitude,
        'cadence': cadence
    }
