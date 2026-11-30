ARG BUILD_FROM=python:3.12-alpine
FROM ${BUILD_FROM}

# Deps de build (au cas ou une roue manquerait pour aarch64), retirees ensuite
RUN apk add --no-cache --virtual .build-deps \
        gcc musl-dev libffi-dev openssl-dev python3-dev \
    && true

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && apk del .build-deps

COPY tmezon2mqtt /app/tmezon2mqtt
COPY hassio_run.py /app/hassio_run.py

WORKDIR /app
CMD [ "python", "hassio_run.py" ]
