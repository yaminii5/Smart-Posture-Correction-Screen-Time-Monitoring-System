import cv2
import mediapipe as mp
import numpy as np
import time
import pygame
import streamlit as st
from datetime import datetime
import math

# ---------------- CONFIG ----------------
st.set_page_config(page_title="Smart Posture Monitor", layout="wide", page_icon="🧘")

# ---------------- CUSTOM CSS ----------------
st.markdown("""
<style>
    .main-header {font-size: 2.5rem; font-weight: bold; text-align: center; color: #1f77b4;}
    .metric-card {background: #f0f2f6; padding: 20px; border-radius: 10px; text-align: center;}
    .good-status {color: #28a745; font-size: 1.5rem; font-weight: bold;}
    .warning-status {color: #ffc107; font-size: 1.5rem; font-weight: bold;}
    .bad-status {color: #dc3545; font-size: 1.5rem; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="main-header">🧘 Smart Posture & Screen-Time Monitor</p>', unsafe_allow_html=True)

# ---------------- INIT ----------------
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)
mp_draw = mp.solutions.drawing_utils
pygame.mixer.init()

# ---------------- SESSION STATE ----------------
if 'start_time' not in st.session_state:
    st.session_state.start_time = None
if 'total_screen_time' not in st.session_state:
    st.session_state.total_screen_time = 0
if 'last_update_time' not in st.session_state:
    st.session_state.last_update_time = None
if 'last_posture_sound' not in st.session_state:
    st.session_state.last_posture_sound = 0
if 'last_break_sound' not in st.session_state:
    st.session_state.last_break_sound = 0
if 'bad_start' not in st.session_state:
    st.session_state.bad_start = None
if 'good_posture_count' not in st.session_state:
    st.session_state.good_posture_count = 0
if 'bad_posture_count' not in st.session_state:
    st.session_state.bad_posture_count = 0
if 'warning_count' not in st.session_state:
    st.session_state.warning_count = 0
if 'total_frames' not in st.session_state:
    st.session_state.total_frames = 0
if 'posture_history' not in st.session_state:
    st.session_state.posture_history = []
if 'angle_history' not in st.session_state:
    st.session_state.angle_history = []

# ---------------- SOUND ----------------
def play_bad():
    try:
        pygame.mixer.music.load("bad posture alert.mp3")
        pygame.mixer.music.play()
    except:
        pass

def play_break():
    try:
        pygame.mixer.music.load("take break alert2.mp3")
        pygame.mixer.music.play()
    except:
        pass

# ---------------- ANGLE CALCULATION ----------------
def calculate_angle(a, b, c):
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180.0:
        angle = 360 - angle
    return angle

def calculate_distance(point1, point2):
    return math.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

# ---------------- UI LAYOUT ----------------
col1, col2 = st.columns([2, 1])

with col2:
    st.markdown("### 📊 Live Dashboard")
    status_placeholder = st.empty()
    angle_placeholder = st.empty()
    timer_placeholder = st.empty()
    alert_placeholder = st.empty()
    
    st.markdown("---")
    st.markdown("### 📈 Activity Insights")
    insights_placeholder = st.empty()
    
    st.markdown("---")
    st.markdown("### 🎯 Posture Score")
    score_placeholder = st.empty()

with col1:
    st.markdown("### 📹 Live Camera Feed")
    video_placeholder = st.empty()
    stop_button = st.button("🛑 Stop Monitoring", type="primary")

# ---------------- CAMERA ----------------
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

BREAK_TIME = 60  # 1 minute

while not stop_button:
    ret, frame = cap.read()
    if not ret:
        st.error("❌ Camera not accessible")
        break

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    results = pose.process(rgb)
    rgb.flags.writeable = True

    posture_status = "Detecting..."
    status_color = (0, 255, 255)
    neck_angle = 0
    
    if results.pose_landmarks:
        landmarks = results.pose_landmarks.landmark
        
        # Start timer when person is detected
        if st.session_state.start_time is None:
            st.session_state.start_time = time.time()
            st.session_state.last_update_time = time.time()
        
        # Update screen time only when person is detected
        current_time = time.time()
        if st.session_state.last_update_time is not None:
            st.session_state.total_screen_time += (current_time - st.session_state.last_update_time)
        st.session_state.last_update_time = current_time
        
        nose = landmarks[mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER]
        left_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP]
        right_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP]
        
        nose_coord = [nose.x * w, nose.y * h]
        left_shoulder_coord = [left_shoulder.x * w, left_shoulder.y * h]
        right_shoulder_coord = [right_shoulder.x * w, right_shoulder.y * h]
        left_hip_coord = [left_hip.x * w, left_hip.y * h]
        right_hip_coord = [right_hip.x * w, right_hip.y * h]
        
        shoulder_mid = [(left_shoulder_coord[0] + right_shoulder_coord[0]) / 2,
                       (left_shoulder_coord[1] + right_shoulder_coord[1]) / 2]
        hip_mid = [(left_hip_coord[0] + right_hip_coord[0]) / 2,
                  (left_hip_coord[1] + right_hip_coord[1]) / 2]
        
        neck_angle = calculate_angle(nose_coord, shoulder_mid, hip_mid)
        head_forward_dist = calculate_distance([nose.x, nose.y], 
            [(left_shoulder.x + right_shoulder.x) / 2, (left_shoulder.y + right_shoulder.y) / 2])
        shoulder_slope = abs(left_shoulder.y - right_shoulder.y)
        
        # Draw reference lines
        cv2.line(frame, (int(nose_coord[0]), int(nose_coord[1])), 
                (int(shoulder_mid[0]), int(shoulder_mid[1])), (255, 255, 0), 2)
        cv2.line(frame, (int(shoulder_mid[0]), int(shoulder_mid[1])), 
                (int(hip_mid[0]), int(hip_mid[1])), (255, 255, 0), 2)
        
        cv2.circle(frame, (int(nose_coord[0]), int(nose_coord[1])), 5, (0, 255, 0), -1)
        cv2.circle(frame, (int(shoulder_mid[0]), int(shoulder_mid[1])), 5, (0, 255, 0), -1)
        cv2.circle(frame, (int(hip_mid[0]), int(hip_mid[1])), 5, (0, 255, 0), -1)
        
        # Posture logic
        if shoulder_slope > 0.1:
            posture_status = "Straighten Shoulders"
            status_color = (0, 165, 255)
            st.session_state.warning_count += 1
        elif neck_angle >= 165:
            posture_status = "Good Posture"
            status_color = (0, 255, 0)
            st.session_state.good_posture_count += 1
        elif neck_angle >= 150:
            posture_status = "Warning (Slight Slouch)"
            status_color = (0, 165, 255)
            st.session_state.warning_count += 1
        elif head_forward_dist > 0.2:
            posture_status = "Bad Posture (Head Forward)"
            status_color = (0, 0, 255)
            st.session_state.bad_posture_count += 1
        else:
            posture_status = "Bad Posture (Slouching)"
            status_color = (0, 0, 255)
            st.session_state.bad_posture_count += 1
        
        st.session_state.total_frames += 1
        
        # Alert logic
        if "Bad" in posture_status:
            if st.session_state.bad_start is None:
                st.session_state.bad_start = time.time()
            elif time.time() - st.session_state.bad_start >= 5:
                if time.time() - st.session_state.last_posture_sound >= 3:
                    play_bad()
                    st.session_state.last_posture_sound = time.time()
        else:
            st.session_state.bad_start = None
        
        # Store history
        st.session_state.posture_history.append(posture_status)
        st.session_state.angle_history.append(neck_angle)
        if len(st.session_state.posture_history) > 100:
            st.session_state.posture_history.pop(0)
            st.session_state.angle_history.pop(0)
        
        mp_draw.draw_landmarks(frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS,
            mp_draw.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
            mp_draw.DrawingSpec(color=(0, 0, 255), thickness=2))
    else:
        posture_status = "No Person Detected"
        status_color = (0, 255, 255)
        # Reset timer when no person detected
        st.session_state.start_time = None
        st.session_state.last_update_time = None
        st.session_state.total_screen_time = 0
        st.session_state.last_break_sound = 0
    
    # Display on frame
    cv2.rectangle(frame, (0, 0), (w, 40), (0, 0, 0), -1)
    cv2.putText(frame, posture_status, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
    
    cv2.rectangle(frame, (0, 45), (250, 75), (0, 0, 0), -1)
    if neck_angle > 0:
        cv2.putText(frame, f"Angle: {int(neck_angle)}deg", (10, 65),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
    
    # Timer
    if st.session_state.start_time is not None:
        elapsed_time = int(st.session_state.total_screen_time)
    else:
        elapsed_time = 0
    
    minutes = elapsed_time // 60
    seconds = elapsed_time % 60
    
    cv2.rectangle(frame, (0, 80), (250, 110), (0, 0, 0), -1)
    cv2.putText(frame, f"Time: {minutes:02d}:{seconds:02d}", (10, 100),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 1)
    
    # Break alert
    break_alert = ""
    if elapsed_time >= BREAK_TIME:
        cv2.rectangle(frame, (0, 115), (w, 155), (0, 0, 255), -1)
        cv2.putText(frame, "TAKE A BREAK!", (w//2 - 100, 140),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        break_alert = "⚠️ TAKE A BREAK!"
        
        if time.time() - st.session_state.last_break_sound >= 10:
            play_break()
            st.session_state.last_break_sound = time.time()
    
    # Update video
    video_placeholder.image(frame, channels="BGR", use_container_width=True)
    
    # Update dashboard
    with col2:
        # Status
        if "Good" in posture_status:
            status_placeholder.success(f"✅ {posture_status}")
        elif "Bad" in posture_status:
            status_placeholder.error(f"❌ {posture_status}")
        else:
            status_placeholder.warning(f"⚠️ {posture_status}")
        
        # Angle
        angle_placeholder.metric("🔄 Neck Angle", f"{int(neck_angle)}°", 
                                 "Ideal: ≥165°" if neck_angle < 165 else "Perfect!")
        
        # Timer
        timer_placeholder.metric("⏱️ Screen Time", f"{minutes:02d}:{seconds:02d}")
        
        # Alert
        if break_alert:
            alert_placeholder.error(break_alert)
        else:
            alert_placeholder.empty()
        
        # Activity Insights
        if st.session_state.total_frames > 0:
            good_pct = (st.session_state.good_posture_count / st.session_state.total_frames) * 100
            bad_pct = (st.session_state.bad_posture_count / st.session_state.total_frames) * 100
            warning_pct = (st.session_state.warning_count / st.session_state.total_frames) * 100
            
            insights_placeholder.markdown(f"""
            - ✅ **Good Posture:** {good_pct:.1f}%
            - ⚠️ **Warnings:** {warning_pct:.1f}%
            - ❌ **Bad Posture:** {bad_pct:.1f}%
            - 📊 **Total Frames:** {st.session_state.total_frames}
            """)
            
            # Posture Score
            score = good_pct
            if score >= 80:
                score_color = "🟢"
                score_text = "Excellent!"
            elif score >= 60:
                score_color = "🟡"
                score_text = "Good"
            elif score >= 40:
                score_color = "🟠"
                score_text = "Needs Improvement"
            else:
                score_color = "🔴"
                score_text = "Poor"
            
            score_placeholder.markdown(f"""
            <div class="metric-card">
                <h1>{score_color} {score:.1f}%</h1>
                <p style="font-size: 1.2rem;">{score_text}</p>
            </div>
            """, unsafe_allow_html=True)

cap.release()
st.success("✅ Monitoring stopped successfully!")
