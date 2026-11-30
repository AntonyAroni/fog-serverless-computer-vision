# Módulo 3: Edge Android (`Kotlin + CameraX`)

App mínima en Kotlin que captura frames a `640x480`, los comprime en JPEG (`quality=75`, ~30–60 KB) con *throttling* (`~1.25 FPS`) y política *drop-frame* no bloqueante, enviándolos por Wi-Fi local al **Fog Gateway** (`POST /infer`).

## Cómo Ejecutar la Demo Completa (Edge → Fog → AWS)

1. **Obtén la IP local de tu laptop** (en la misma red Wi-Fi que tu celular):
   ```bash
   hostname -I
   ```
   (Por ejemplo: `192.168.1.45`).

2. **Inicia el Fog Gateway** en tu laptop:
   ```bash
   cd /home/antony/Documents/CLOUD/trabajo_final_fog_serverless/Project/fog_gateway
   .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
   ```

3. **Abre `Project/edge_android/` en Android Studio**:
   - Espera a que sincronice Gradle y compila/instala la app en tu celular Android (por USB Debugging).
   - En el campo de texto de la app, escribe `http://<IP_DE_TU_LAPTOP>:8000/infer` y presiona **Iniciar Fog**.

4. **Verifica el flujo completo y métricas**:
   - En el celular verás en vivo la latencia Fog (`ms`), los objetos detectados y si el evento fue reenviado a AWS (`AWS: true/false`).
   - En tu laptop puedes consultar:
     - Métricas Fog vs Cloud: `http://127.0.0.1:8000/metrics`
     - Eventos guardados en DynamoDB: `https://hmzr0nrpoh.execute-api.us-east-1.amazonaws.com/events?device_id=edge-android-01`
