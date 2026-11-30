ARG BUILD_FROM
FROM ${BUILD_FROM}

# Python + dependances (wheels musllinux dispo pour aarch64/amd64)
RUN apk add --no-cache python3 py3-pip

COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt

COPY tmezon2mqtt /app/tmezon2mqtt
COPY run.sh /run.sh
RUN chmod a+x /run.sh

WORKDIR /app
CMD [ "/run.sh" ]
