FROM docker.io/library/debian:bookworm-slim@sha256:311f7a192fd9a92b165a86b32fa3aae9005b11849bfb1db2d4fd784559ee464f
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3=3.11.2-1+b1 smartmontools=7.3-1+b1 util-linux=2.38.1-5+deb12u4 \
 && rm -rf /var/lib/apt/lists/* \
 && touch /tmp/termination-log
COPY containers/bm-smart-check/check.py /opt/bm-smart-check/check.py
USER 65532:65532
ENTRYPOINT ["/usr/bin/python3", "-B", "-u"]
CMD ["/opt/bm-smart-check/check.py"]
