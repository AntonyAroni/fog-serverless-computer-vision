# Módulo 3: Edge Android (`Kotlin + CameraX`)

App mínima en Kotlin. Hace lo siguiente:

- Captura frames a `640x480`.
- Los comprime en JPEG (`quality=75`, ~30–60 KB).
- Limita la frecuencia de envío (*throttling*, `~1.25 FPS`) con una política *drop-frame* no bloqueante.
- Los envía por Wi-Fi local al **Fog Gateway** (`POST /infer`).

## Cómo ejecutar la demo completa (Edge → Fog → AWS)

1. **Obtén la IP local de tu laptop**, que debe estar en la misma red Wi-Fi que tu celular:
   ```bash
   hostname -I      # Linux
   ipconfig         # Windows (dirección IPv4 del adaptador Wi-Fi)
   ```
   Por ejemplo: `192.168.1.45`.

2. **Inicia el Fog Gateway** en tu laptop. La configuración (`AWS_EVENTS_URL`) se explica en [`fog_gateway/README.md`](../fog_gateway/README.md):
   ```bash
   cd fog_gateway
   .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
   ```

3. **Abre `edge_android/` en Android Studio**:
   - Espera a que Gradle sincronice, y compila e instala la app en tu celular Android (con USB Debugging).
   - En el campo de texto de la app, escribe `http://<IP_DE_TU_LAPTOP>:8000/infer` y presiona **Iniciar Fog**.

4. **Verifica el flujo completo y las métricas**:
   - En el celular verás en vivo:
     - la latencia del fog (`ms`);
     - los objetos detectados;
     - si el evento se reenvió a AWS (`AWS: true/false`).
   - En tu laptop puedes consultar:
     - las métricas Fog vs Cloud en `http://127.0.0.1:8000/metrics`;
     - los eventos guardados en DynamoDB con `GET <AWS_EVENTS_URL>?device_id=edge-android-01`, donde la URL es la de tu `.env`.
