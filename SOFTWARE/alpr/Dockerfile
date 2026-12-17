FROM ultralytics/ultralytics:latest-jetson-jetpack6

COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /workspace