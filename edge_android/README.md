# Módulo 3: Edge Android (`Kotlin + CameraX`)

App Android de 4 pantallas para la capa Edge del sistema **Fog + Serverless**:

1. **Cámara:** Vista en vivo (`640x480`), recuadros y etiquetas sobre el video, estado del nodo (mDNS / manual / modo sin Fog), medición de **RTT** (`ms`) y botón de captura manual.
2. **Historial:** Consulta `GET /events?device_id=` con miniaturas (`foto_url`) y filtros por fecha (`YYYY-MM-DD`) y clase.
3. **Alertas:** Consulta `GET /events?alert=1` automáticamente cada `5 s` mientras la app está abierta.
4. **Ajustes:** Configuración persistida con DataStore (`device_id`, URL manual de respaldo, FPS `1–5` — por defecto `3 FPS` — y calidad JPEG `40–95`) + re-escaneo mDNS (`_fogcv._tcp`).

## Configuración (sin secretos en el repo)

1. Copia [`local.properties.example`](local.properties.example) a `local.properties` (ignorado por git) y completa:
   - `sdk.dir`: ruta de tu Android SDK
   - `AWS_API_URL`: salida `ApiUrl` del stack `fogcv-dev` (sin `/events`)
   - `AWS_API_KEY_LECTURA`: valor de `ApiKeyLecturaId` (`bash infra/obtener-api-key.sh dev lectura`)

## Compilar desde terminal (Gradle Wrapper)

```bash
cd edge_android
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

## Cómo funciona la conexión
- **mDNS automático:** Al abrir la app, busca el servicio `_fogcv._tcp.` anunciado por `fog_gateway/`.
- **Modo sin Fog:** Si el nodo Fog no responde (o no hay ninguno en la red), la app cambia automáticamente a `POST <AWS_API_URL>/infer` (Fase 6) usando `x-api-key` de lectura y sigue dibujando las detecciones.
- **Vuelta al fog:** en modo sin Fog prueba `GET /health` del nodo cada 10 s y vuelve solo cuando responde. Las peticiones al fog tienen timeouts de 2 s.
- **Wi-Fi primero:** las peticiones al fog salen atadas a la red Wi-Fi (`WifiNetwork.kt`), aunque Android prefiera los datos móviles porque el Wi-Fi no tiene internet (problema de la Fase 5).
- **`device_id` por celular:** la primera vez se genera uno propio (`cel-<modelo>-<4 hex>`), para que dos celulares no mezclen sus eventos. Se puede cambiar en Ajustes.
- **Ida y vuelta para el Experimento 2:** cada frame deja una línea CSV en logcat:

  ```bash
  adb logcat -s FogRTT
  # epoch_ms,origen,device_id,ida_vuelta_ms,servidor_ms,edge_ms,bytes
  ```
