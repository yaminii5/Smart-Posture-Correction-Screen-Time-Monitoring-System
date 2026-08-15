import cv2
import mediapipe as mp
import numpy as np
import time
import pygame
import math
import csv
import os
from datetime import datetime

# ---------------- INIT ----------------
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

pygame.mixer.init()

# ---------------- TIMER ----------------
start_time = None  # Will start when person is detected
break_time = 60  # seconds (1 minute)
total_screen_time = 0  # Accumulated screen time
last_update_time = None

last_posture_sound = 0
last_break_sound = 0
bad_start = None

# ---------------- SESSION TRACKING ----------------
session_start = datetime.now()
good_posture_count = 0
warning_posture_count = 0
bad_posture_count = 0
total_frames = 0

# ---------------- SOUND ----------------
def play_bad():
    try:
        pygame.mixer.music.load("alert.mp3")
        pygame.mixer.music.play()
    except:
        print("Audio file 'bad posture alert.mp3' not found")

def play_break():
    try:
        pygame.mixer.music.load("alert2.mp3")
        pygame.mixer.music.play()
    except:
        print("Audio file 'take break alert2.mp3' not found")

# ---------------- ANGLE CALCULATION ----------------
def calculate_angle(a, b, c):
    """Calculate angle between three points (a-b-c) where b is the vertex"""
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    
    if angle > 180.0:
        angle = 360 - angle
    
    return angle

def calculate_distance(point1, point2):
    """Calculate Euclidean distance between two points"""
    return math.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

# ---------------- MAIN LOOP ----------------
print("Starting Posture Detection System...")
print("Press ESC to exit")
print("="*50)

while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to grab frame")
        break

    # Flip for mirror view
    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    
    # Convert to RGB for MediaPipe
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    results = pose.process(rgb)
    rgb.flags.writeable = True

    posture_status = "Detecting..."
    status_color = (0, 255, 255)  # Yellow
    neck_angle = 0
    
    if results.pose_landmarks:
        landmarks = results.pose_landmarks.landmark
        
        # Start timer when person is detected
        if start_time is None:
            start_time = time.time()
            last_update_time = time.time()
        
        # Update screen time only when person is detected
        current_time = time.time()
        if last_update_time is not None:
            total_screen_time += (current_time - last_update_time)
        last_update_time = current_time
        
        # Get key landmarks with visibility check
        nose = landmarks[mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER]
        left_ear = landmarks[mp_pose.PoseLandmark.LEFT_EAR]
        right_ear = landmarks[mp_pose.PoseLandmark.RIGHT_EAR]
        left_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP]
        right_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP]
        
        # Convert normalized coordinates to pixel coordinates
        nose_coord = [nose.x * w, nose.y * h]
        left_shoulder_coord = [left_shoulder.x * w, left_shoulder.y * h]
        right_shoulder_coord = [right_shoulder.x * w, right_shoulder.y * h]
        left_hip_coord = [left_hip.x * w, left_hip.y * h]
        right_hip_coord = [right_hip.x * w, right_hip.y * h]
        
        # Calculate midpoints
        shoulder_mid = [(left_shoulder_coord[0] + right_shoulder_coord[0]) / 2,
                       (left_shoulder_coord[1] + right_shoulder_coord[1]) / 2]
        hip_mid = [(left_hip_coord[0] + right_hip_coord[0]) / 2,
                  (left_hip_coord[1] + right_hip_coord[1]) / 2]
        
        # Calculate neck angle (nose-shoulder-hip for better detection)
        neck_angle = calculate_angle(nose_coord, shoulder_mid, hip_mid)
        
        # Calculate head forward distance (horizontal distance from ear to shoulder)
        head_forward_dist = calculate_distance(
            [nose.x, nose.y], 
            [(left_shoulder.x + right_shoulder.x) / 2, (left_shoulder.y + right_shoulder.y) / 2]
        )
        
        # Calculate shoulder alignment (check if shoulders are level)
        shoulder_slope = abs(left_shoulder.y - right_shoulder.y)
        
        # Draw reference lines
        cv2.line(frame, (int(nose_coord[0]), int(nose_coord[1])), 
                (int(shoulder_mid[0]), int(shoulder_mid[1])), (255, 255, 0), 2)
        cv2.line(frame, (int(shoulder_mid[0]), int(shoulder_mid[1])), 
                (int(hip_mid[0]), int(hip_mid[1])), (255, 255, 0), 2)
        
        # Draw key points
        cv2.circle(frame, (int(nose_coord[0]), int(nose_coord[1])), 5, (0, 255, 0), -1)
        cv2.circle(frame, (int(shoulder_mid[0]), int(shoulder_mid[1])), 5, (0, 255, 0), -1)
        cv2.circle(frame, (int(hip_mid[0]), int(hip_mid[1])), 5, (0, 255, 0), -1)
        
        # -------- POSTURE LOGIC --------
        total_frames += 1
        
        # Check for tilted shoulders
        if shoulder_slope > 0.1:
            posture_status = "Straighten Shoulders"
            status_color = (0, 165, 255)  # Orange
            warning_posture_count += 1
        
        # Check neck angle FIRST (HIGHER angle = BETTER posture)
        elif neck_angle >= 165:
            posture_status = "Good Posture"
            status_color = (0, 255, 0)  # Green
            good_posture_count += 1
        
        elif neck_angle >= 150:
            posture_status = "Warning (Slight Slouch)"
            status_color = (0, 165, 255)  # Orange
            warning_posture_count += 1
        
        # Check for head too far forward
        elif head_forward_dist > 0.2:
            posture_status = "Bad Posture (Head Forward)"
            status_color = (0, 0, 255)  # Red
            bad_posture_count += 1
        
        else:
            posture_status = "Bad Posture (Slouching)"
            status_color = (0, 0, 255)  # Red
            bad_posture_count += 1
        
        # -------- BAD POSTURE ALERT --------
        if "Bad" in posture_status:
            if bad_start is None:
                bad_start = time.time()
            elif time.time() - bad_start >= 5:
                if time.time() - last_posture_sound >= 3:
                    play_bad()
                    last_posture_sound = time.time()
                    print(f"⚠️ Bad posture detected! Angle: {int(neck_angle)}°")
        else:
            bad_start = None
        
        # Draw pose landmarks
        mp_draw.draw_landmarks(
            frame, 
            results.pose_landmarks, 
            mp_pose.POSE_CONNECTIONS,
            mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
            mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2)
        )
    
    else:
        posture_status = "No Person Detected"
        status_color = (0, 255, 255)
        # Reset timer when no person detected
        start_time = None
        last_update_time = None
        total_screen_time = 0
        last_break_sound = 0
    
    # Display on frame
    cv2.rectangle(frame, (0, 0), (w, 40), (0, 0, 0), -1)
    cv2.putText(frame, posture_status, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
    
    cv2.rectangle(frame, (0, 45), (250, 75), (0, 0, 0), -1)
    if neck_angle > 0:
        cv2.putText(frame, f"Angle: {int(neck_angle)}deg", (10, 65),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
    
    # Timer
    if start_time is not None:
        elapsed_time = int(total_screen_time)
    else:
        elapsed_time = 0
    
    minutes = elapsed_time // 60
    seconds = elapsed_time % 60
    
    cv2.rectangle(frame, (0, 80), (250, 110), (0, 0, 0), -1)
    cv2.putText(frame, f"Time: {minutes:02d}:{seconds:02d}", (10, 100),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 1)
    
    # -------- BREAK REMINDER --------
    if elapsed_time >= break_time:
        cv2.rectangle(frame, (0, 115), (w, 155), (0, 0, 255), -1)
        cv2.putText(frame, "TAKE A BREAK!", (w//2 - 100, 140),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        if time.time() - last_break_sound >= 10:
            play_break()
            last_break_sound = time.time()
            print(f"⏰ Break reminder! You've been working for {minutes} minute(s)")
    
    # -------- DISPLAY POSTURE STATUS --------
    
    # Display instructions
    cv2.putText(frame, "ESC to exit", (10, h - 10),
               cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
    
    # Show frame
    cv2.imshow("Smart Posture Monitor", frame)
    
    # Exit on ESC key
    if cv2.waitKey(1) & 0xFF == 27:
        print("\nExiting...")
        break

# ---------------- SAVE SESSION DATA ----------------
def save_session_data():
    csv_path = "results/posture_logs.csv"
    file_exists = os.path.isfile(csv_path)
    
    session_end = datetime.now()
    duration = int(total_screen_time)
    
    good_pct = (good_posture_count / total_frames * 100) if total_frames > 0 else 0
    warning_pct = (warning_posture_count / total_frames * 100) if total_frames > 0 else 0
    bad_pct = (bad_posture_count / total_frames * 100) if total_frames > 0 else 0
    
    with open(csv_path, 'a', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['Timestamp', 'Duration(s)', 'Good%', 'Warning%', 'Bad%', 'TotalFrames'])
        writer.writerow([session_start.strftime('%Y-%m-%d %H:%M:%S'), duration, 
                        f"{good_pct:.1f}", f"{warning_pct:.1f}", f"{bad_pct:.1f}", total_frames])
    
    print(f"\n📊 Session saved to {csv_path}")
    print(f"Duration: {duration}s | Good: {good_pct:.1f}% | Warning: {warning_pct:.1f}% | Bad: {bad_pct:.1f}%")

save_session_data()

# Cleanup
cap.release()
cv2.destroyAllWindows()
print("Application closed successfully")
