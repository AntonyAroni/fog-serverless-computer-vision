# Imagen de la Lambda inferir_nube (Fase 6). Se construye y se sube con infra/subir-imagen.sh (o .ps1).
#
# Etapa 1: exporta YOLOv8n a ONNX con ultralytics, igual que el fog (`export(format="onnx", imgsz=640)`).
# Torch y ultralytics solo existen en esta etapa: la imagen final no los lleva.
FROM python:3.12-slim AS modelo

# Un solo RUN y un venv que se borra al final: la capa queda solo con el modelo. Torch ocupa varios GB y,
# en entornos como CloudShell, Docker copia cada capa completa: con varias capas se llena el disco.
WORKDIR /modelo
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && python -m venv /tmp/exportar \
    && /tmp/exportar/bin/pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        torch==2.15.0+cpu torchvision==0.29.2+cpu \
    && /tmp/exportar/bin/pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
        torch==2.15.0+cpu torchvision==0.29.2+cpu ultralytics==8.4.222 onnx==1.23.2 \
    && /tmp/exportar/bin/python -c "from ultralytics import YOLO; YOLO('yolov8n.pt').export(format='onnx', imgsz=640)" \
    && test -f yolov8n.onnx \
    && rm -rf /tmp/exportar /root/.cache /root/.config yolov8n.pt /var/lib/apt/lists/*

# Etapa 2: la Lambda, solo con onnxruntime, OpenCV y numpy.
FROM public.ecr.aws/lambda/python:3.12

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt
COPY --from=modelo /modelo/yolov8n.onnx /opt/modelo/yolov8n.onnx
COPY app.py yolo_onnx.py __init__.py ${LAMBDA_TASK_ROOT}/inferir_nube/

ENV MODEL_PATH=/opt/modelo/yolov8n.onnx
CMD ["inferir_nube.app.handler"]
