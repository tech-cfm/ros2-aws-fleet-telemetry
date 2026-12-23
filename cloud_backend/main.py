import os
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(title="AMR Fleet Cloud API")

# Allow our JavaScript dashboard (Step 4) to call this API from a browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Read database connection string from environment variables (12-Factor App best practice)
DB_URL = os.getenv("DATABASE_URL", "postgresql://fleet_user:fleet_pass@db:5432/fleet_db")

def get_db_connection():
    return psycopg2.connect(DB_URL, cursor_factory=RealDictCursor)

# 1. Pydantic Data Validation Model (like TypeScript interfaces + Zod in JS)
class TelemetryIn(BaseModel):
    robot_id: str
    x: float
    y: float
    velocity_mps: float
    nearest_obstacle_m: float
    battery_pct: float
    status: str

class CommandIn(BaseModel):
    robot_id: str
    linear_x: float
    angular_z: float

# 2. Initialize PostgreSQL tables automatically on startup
@app.on_event("startup")
def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS robot_telemetry (
            id SERIAL PRIMARY KEY,
            robot_id VARCHAR(50) NOT NULL,
            x DOUBLE PRECISION NOT NULL,
            y DOUBLE PRECISION NOT NULL,
            velocity_mps DOUBLE PRECISION NOT NULL,
            nearest_obstacle_m DOUBLE PRECISION NOT NULL,
            battery_pct DOUBLE PRECISION NOT NULL,
            status VARCHAR(30) NOT NULL,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS robot_commands (
            id SERIAL PRIMARY KEY,
            robot_id VARCHAR(50) NOT NULL,
            linear_x DOUBLE PRECISION NOT NULL,
            angular_z DOUBLE PRECISION NOT NULL,
            executed BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

# 3. Endpoint: Robot posts live sensor data here
@app.post("/api/telemetry")
def ingest_telemetry(data: TelemetryIn):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO robot_telemetry (robot_id, x, y, velocity_mps, nearest_obstacle_m, battery_pct, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (data.robot_id, data.x, data.y, data.velocity_mps, data.nearest_obstacle_m, data.battery_pct, data.status)
    )
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "Telemetry stored"}

# 4. Endpoint: Dashboard fetches the latest 50 readings for charts & map
@app.get("/api/telemetry/{robot_id}")
def get_telemetry(robot_id: str, limit: int = 50):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM robot_telemetry WHERE robot_id = %s ORDER BY recorded_at DESC LIMIT %s",
        (robot_id, limit)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

# 5. Endpoint: Dashboard queues a movement command (e.g., Drive or Emergency Stop)
@app.post("/api/commands")
def create_command(cmd: CommandIn):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO robot_commands (robot_id, linear_x, angular_z) VALUES (%s, %s, %s) RETURNING id",
        (cmd.robot_id, cmd.linear_x, cmd.angular_z)
    )
    cmd_id = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return {"command_id": cmd_id, "status": "QUEUED"}

# 6. Endpoint: Robot polls for unexecuted commands and marks them executed
@app.get("/api/commands/{robot_id}/next")
def fetch_next_command(robot_id: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE robot_commands
        SET executed = TRUE
        WHERE id = (
            SELECT id FROM robot_commands
            WHERE robot_id = %s AND executed = FALSE
            ORDER BY created_at ASC
            LIMIT 1
        )
        RETURNING id, linear_x, angular_z;
        """,
        (robot_id,)
    )
    cmd = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return cmd or {"command": None}
