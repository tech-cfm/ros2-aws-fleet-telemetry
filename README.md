Cloud-Connected Autonomous Mobile Robot (AMR) Fleet Telemetry & Control

An end-to-end robotics telemetry and command-and-control pipeline bridging a ROS 2 Humble physics simulation (edge) with a containerized FastAPI + PostgreSQL backend deployed on AWS EC2 (cloud), visualized via a live HTML5 Canvas / JavaScript operator console.

System Architecture

Hide Code
Download diagram SVG
ASCII
[ Edge: Docker + ROS 2 Humble ]               [ Cloud: AWS EC2 ]                  [ Operator Console ]
┌─────────────────────────────┐         ┌───────────────────────────┐         ┌────────────────────────┐
│ Gazebo Physics (TurtleBot3) │         │ FastAPI (REST + Pydantic) │         │ HTML5 Canvas & JS UI   │
│  ├─ /odom (X, Y, Velocity)  │         │  ├─ POST /api/telemetry   │◄────────┤  ├─ Live 2D Trajectory │
│  └─ /scan (360° LiDAR)      │         │  ├─ GET  /api/telemetry   │         │  ├─ LiDAR Safety Halo  │
│             │               │  HTTP   │  └─ Atomic Command Queue  │  HTTP   │  └─ Remote E-Stop/Drive│
│  Python rclpy Bridge Node   ├────────►│             │             │         └────────────────────────┘
│  (Non-blocking HTTP client) │         │   PostgreSQL 15 Database  │
└─────────────────────────────┘         └───────────────────────────┘
Use code with caution.

Key Engineering Highlights

• Edge-to-Cloud Resilience: Implemented short-timeout (0.5s) HTTP telemetry streaming and exception handling inside the rclpy node so network latency or Wi-Fi drops never block ROS 2 sensor callbacks or safety loops.
• Atomic Command Queue: Engineered race-condition-free remote command execution (DRIVE, ORBIT, E-STOP) using atomic PostgreSQL UPDATE ... WHERE id = (SELECT ... LIMIT 1) RETURNING queries.
• Physics-Informed Telemetry: Modeled dynamic battery depletion based on idle draw plus real-time linear motor velocity, paired with automated < 0.5m LiDAR proximity alerts.
• Reproducible Containerization: Isolated ROS 2 Humble dependencies and cloud microservices using multi-stage Dockerfiles and Docker Compose healthchecks.

Tech Stack

• Robotics & Edge: ROS 2 Humble, Gazebo, Python (rclpy), TurtleBot3 (Differential Drive + 360° LiDAR)
• Cloud & Backend: Python, FastAPI, Pydantic, PostgreSQL, Docker, AWS EC2
• Frontend: Vanilla JavaScript (ES6+), HTML5 Canvas, CSS Grid

Quick Start

1. Cloud Deployment (AWS EC2):bash
docker compose -f docker-compose.cloud.yml up -d --build
Use code with caution.
2. Edge Simulation (Local):bash
docker compose up -d robot-sim
docker exec -it turtlebot_sim ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
Use code with caution.
3. Start Telemetry Bridge & Dashboard:bash
docker exec -it turtlebot_sim bash -c "source /ros2_ws/install/setup.bash && ros2 run fleet_bridge telemetry_node"
open dashboard/index.html
Use code with caution.