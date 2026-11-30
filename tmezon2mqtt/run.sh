#!/usr/bin/with-contenv bashio
# Lit les options de l'add-on + recupere le broker Mosquitto via les services Supervisor.

export TMEZON_DEVICE_ID="$(bashio::config 'device_id')"
export TMEZON_IP="$(bashio::config 'ip')"
export TMEZON_LOCAL_KEY="$(bashio::config 'local_key')"

if bashio::config.true 'snapshot'; then
    export TMEZON_SNAPSHOT="true"
else
    export TMEZON_SNAPSHOT="false"
fi

# Broker MQTT fourni automatiquement par Home Assistant (service mqtt:need)
if bashio::services.available "mqtt"; then
    export MQTT_HOST="$(bashio::services mqtt 'host')"
    export MQTT_PORT="$(bashio::services mqtt 'port')"
    export MQTT_USERNAME="$(bashio::services mqtt 'username')"
    export MQTT_PASSWORD="$(bashio::services mqtt 'password')"
    bashio::log.info "Broker MQTT: ${MQTT_HOST}:${MQTT_PORT}"
else
    bashio::log.warning "Aucun service MQTT declare — configure Mosquitto."
fi

bashio::log.info "Demarrage tmezon2mqtt pour ${TMEZON_IP} ..."
exec python3 -m tmezon2mqtt
