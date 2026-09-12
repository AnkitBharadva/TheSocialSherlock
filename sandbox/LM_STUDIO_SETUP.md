# 🛡️ SENTINEL OSINT Pipeline — LM Studio Setup Guide

## Step 1: Download LM Studio

1. Go to **https://lmstudio.ai/** and download the installer for your OS (Windows in your case)
2. Install and launch LM Studio

---

## Step 2: Download the Qwen 3.5 Model

1. Open LM Studio
2. Click the **Search** bar (magnifying glass icon on the left sidebar)
3. Search for: `Qwen3.5`
4. Look for one of these recommended models:
   - **Qwen3.5-27B** — Best quality, needs ~20GB VRAM
   - **Qwen3.5-14B** — Good balance, needs ~10GB VRAM  
   - **Qwen3.5-7B** — Lighter, needs ~5GB VRAM
5. Click **Download** on the GGUF version (Q4_K_M or Q5_K_M quantization recommended)
6. Wait for the download to complete

> **Tip**: If you have 32GB+ RAM and a decent GPU, go for the 27B model for best classification accuracy.

---

## Step 3: Load the Model

1. Click the **Chat** icon (left sidebar) or the **Local Server** icon
2. Select your downloaded Qwen model from the dropdown
3. Click **Load**
4. Wait for the model to fully load (check the status bar at the bottom)

---

## Step 4: Start the Local Server

1. Click the **Local Server** icon (looks like `<->`) on the left sidebar
2. You should see the server settings:
   - **Port**: `1234` (default — this is what our pipeline expects)
   - **Enable CORS**: ✅ Turn this ON
   - **Cross-Origin Resource Sharing (CORS)**: Set to `*`
3. Click **Start Server**
4. You should see: `Server started on port 1234`

---

## Step 5: Verify the Connection

Open a terminal and run:

```bash
curl http://localhost:1234/v1/models
```

You should see a JSON response listing your loaded model. Example:
```json
{
  "data": [
    {
      "id": "qwen3.5-27b",
      "object": "model",
      ...
    }
  ]
}
```

---

## Step 6: Update Pipeline Model Name (if needed)

The pipeline expects `LLM_MODEL_NAME=qwen3.5` by default. If your model has a different ID:

1. Check the model ID from the curl response above
2. Update in one of these places:
   - **`.env` file**: `LLM_MODEL_NAME=your-model-id`
   - **`docker-compose.yml`**: Under `osint-app > environment > LLM_MODEL_NAME`
   - **`config.py`**: Change the default value

---

## Step 7: Docker Network Access

When running the OSINT pipeline in Docker, the containers access LM Studio on your host via:
```
http://host.docker.internal:1234/v1
```

This is already configured in `docker-compose.yml` with:
```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
```

**No additional configuration needed** — Docker handles the routing automatically.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `Connection refused` on port 1234 | Make sure LM Studio server is started and model is loaded |
| Model too slow | Use a smaller quantization (Q4_K_S) or smaller model (7B/14B) |
| Out of memory | Close other GPU apps, or use a smaller model |
| Docker can't reach LM Studio | Ensure LM Studio binds to `0.0.0.0` (check server settings) |
| Wrong model name | Check `curl localhost:1234/v1/models` and update `LLM_MODEL_NAME` |

---

## Optional: LM Studio Settings for Best Performance

In LM Studio's server settings, set:
- **Context Length**: 4096 (matches our `LLM_MAX_TOKENS`)
- **GPU Layers**: Max (offload as much as possible to GPU)
- **Batch Size**: 512
- **Threads**: CPU Thread count (auto is fine)
