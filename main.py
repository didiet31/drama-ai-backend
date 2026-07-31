# drama-ai-backend/main.py
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import uuid
import json
import os
from datetime import datetime

# Inisialisasi app
app = FastAPI(
    title="Drama AI Film Maker API",
    description="Generate drama films from title using AI",
    version="1.0.0",
)

# CORS - biar frontend bisa akses
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://*.vercel.app",  # Semua domain Vercel
        "https://drama-ai.vercel.app",  # Ganti dengan domain Anda nanti
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# MODELS (Pydantic)
# ============================================

class CharacterInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    gender: str = Field(default="female", pattern="^(male|female)$")
    age: int = Field(default=25, ge=18, le=80)
    appearance: str = Field(default="", max_length=500)

class GenerateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Judul drama")
    genre: str = Field(default="romance", description="romance|historical|modern|fantasy")
    duration: int = Field(default=300, ge=60, le=600, description="Durasi detik")
    characters: Optional[List[CharacterInput]] = Field(default=None)
    style: str = Field(default="cinematic")

class GenerateResponse(BaseModel):
    task_id: str
    status: str
    message: str
    websocket_url: Optional[str] = None

class TaskStatus(BaseModel):
    task_id: str
    status: str  # queued|processing|completed|failed
    progress: int = 0
    current_scene: int = 0
    total_scenes: int = 0
    message: str = ""
    video_url: Optional[str] = None
    error: Optional[str] = None

# ============================================
# IN-MEMORY STORAGE (Sementara, nanti ganti database)
# ============================================

tasks: Dict[str, Dict] = {}

# ============================================
# API ENDPOINTS
# ============================================

@app.get("/")
async def root():
    return {
        "service": "Drama AI Film Maker",
        "version": "1.0.0",
        "status": "running",
        "gpu_connected": False,  # Nanti cek ke RunPod
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

@app.post("/api/v1/generate", response_model=GenerateResponse)
async def create_generation(request: GenerateRequest):
    """
    Memulai generate film baru dari judul
    """
    task_id = str(uuid.uuid4())
    
    # Simpan task
    tasks[task_id] = {
        "task_id": task_id,
        "title": request.title,
        "genre": request.genre,
        "duration": request.duration,
        "characters": [c.dict() for c in request.characters] if request.characters else [],
        "status": "queued",
        "progress": 0,
        "current_scene": 0,
        "total_scenes": 0,
        "message": "Menunggu antrian...",
        "video_url": None,
        "error": None,
        "created_at": datetime.utcnow().isoformat(),
    }
    
    # TODO: Kirim ke RunPod GPU untuk processing
    # Untuk sekarang, simulasi dengan background task
    
    return GenerateResponse(
        task_id=task_id,
        status="queued",
        message="Film generation started. Check status via /api/v1/status/{task_id}",
        websocket_url=f"/ws/{task_id}",
    )

@app.get("/api/v1/status/{task_id}", response_model=TaskStatus)
async def get_status(task_id: str):
    """
    Cek status generate task
    """
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task = tasks[task_id]
    return TaskStatus(
        task_id=task["task_id"],
        status=task["status"],
        progress=task["progress"],
        current_scene=task["current_scene"],
        total_scenes=task["total_scenes"],
        message=task["message"],
        video_url=task.get("video_url"),
        error=task.get("error"),
    )

@app.get("/api/v1/tasks")
async def list_tasks():
    """
    List semua tasks (untuk debugging)
    """
    return {"tasks": list(tasks.values())}

# ============================================
# WEBSOCKET (Real-time progress)
# ============================================

from fastapi import WebSocket, WebSocketDisconnect

@app.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    await websocket.accept()
    try:
        while True:
            # Kirim status terbaru setiap 2 detik
            if task_id in tasks:
                await websocket.send_json(tasks[task_id])
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")

# ============================================
# SIMULASI GENERATION (Nanti ganti ke RunPod)
# ============================================

import asyncio

@app.post("/api/v1/simulate/{task_id}")
async def simulate_generation(task_id: str, background_tasks: BackgroundTasks):
    """
    Simulasi generate film (untuk testing tanpa GPU)
    """
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    async def run_simulation():
        task = tasks[task_id]
        task["status"] = "processing"
        task["total_scenes"] = 5
        
        stages = [
            (10, "Menulis naskah...", 0),
            (25, "Mendaftarkan karakter...", 0),
            (40, "Generate adegan 1/5...", 1),
            (55, "Generate adegan 2/5...", 2),
            (70, "Generate adegan 3/5...", 3),
            (85, "Generate adegan 4/5...", 4),
            (95, "Generate adegan 5/5...", 5),
            (100, "Menggabungkan video...", 5),
        ]
        
        for progress, message, scene in stages:
            task["progress"] = progress
            task["message"] = message
            task["current_scene"] = scene
            await asyncio.sleep(3)  # Simulasi 3 detik per stage
        
        # Selesai
        task["status"] = "completed"
        task["progress"] = 100
        task["message"] = "Film selesai dibuat!"
        task["video_url"] = f"https://example.com/videos/{task_id}.mp4"
    
    # Jalankan di background
    asyncio.create_task(run_simulation())
    
    return {"message": "Simulation started"}

# ============================================
# RUNPOD INTEGRATION (Nanti implementasi)
# ============================================

@app.post("/api/v1/runpod/webhook")
async def runpod_webhook(task_id: str, result: dict):
    """
    Webhook untuk menerima hasil dari RunPod GPU
    """
    if task_id in tasks:
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["video_url"] = result.get("video_url")
        tasks[task_id]["message"] = "Film selesai dibuat di GPU!"
    return {"received": True}

# ============================================
# RUN
# ============================================

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
