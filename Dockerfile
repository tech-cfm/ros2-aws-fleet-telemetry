# 1. Pull the official ROS 2 Humble desktop image (includes 3D GUI tools like Gazebo)
FROM osrf/ros:humble-desktop

# 2. Prevent interactive prompts during package installation (crucial for automated builds)
ENV DEBIAN_FRONTEND=noninteractive

# 3. Install the TurtleBot3 3D simulator, navigation packages, and Python's package manager
RUN apt-get update && apt-get install -y \
    ros-humble-turtlebot3-gazebo \
    ros-humble-turtlebot3-navigation2 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# 4. Install Python libraries for AWS (boto3), PostgreSQL (psycopg2), and HTTP requests
RUN pip3 install boto3 psycopg2-binary requests

# 5. Tell the simulator which robot hardware model to load ('waffle' includes a camera + LiDAR)
ENV TURTLEBOT3_MODEL=waffle

# 6. Set the working directory inside the container
WORKDIR /ros2_ws

# 7. Automatically load ROS 2 environment variables every time we open a terminal in the container
RUN echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc

