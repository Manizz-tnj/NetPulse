FROM redis:7-alpine

WORKDIR /app

RUN apk add --no-cache \
    python3 \
    py3-pip \
    py3-pydantic \
    py3-pydantic-settings \
    py3-sqlalchemy \
    py3-asyncpg \
    py3-aiosqlite \
    py3-psycopg2 \
    py3-cryptography \
    py3-bcrypt \
    py3-psutil \
    py3-httpx \
    py3-dnspython \
    py3-paramiko \
    py3-docker-py \
    py3-pytest \
    py3-pytest-asyncio \
    iputils \
    traceroute \
    iproute2 \
    tcpdump \
    libpcap \
    net-snmp-tools

COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages \
    fastapi==0.115.6 \
    uvicorn==0.34.0 \
    websockets==14.1 \
    icmplib==3.0.4 \
    pysnmp==7.1.16 \
    scapy==2.6.1 \
    PyJWT==2.10.1

COPY app /app/app
COPY tests /app/tests
COPY pytest.ini /app/pytest.ini

EXPOSE 8000

ENTRYPOINT []
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
