FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    python3 \
    python3-venv \
    mininet \
    openvswitch-switch \
    iputils-ping \
    iperf \
    net-tools \
    iproute2 \
    traceroute

COPY requirements.txt /app/requirements.txt

# Ubuntu 24.04 refuses system-wide pip; system site packages keep apt's Mininet and OVS bindings.
RUN python3 -m venv --system-site-packages /opt/venv
ENV PATH=/opt/venv/bin:$PATH

RUN pip install --no-cache-dir -r /app/requirements.txt

RUN pip check

COPY ryu_topo.py /app/ryu_topo.py
COPY osken_manager.py /app/osken_manager.py
COPY openflow_utils.py /app/openflow_utils.py
COPY policy_config.py /app/policy_config.py
COPY ovs_qos.py /app/ovs_qos.py
COPY traffic_policy.py /app/traffic_policy.py
COPY experiment_metrics.py /app/experiment_metrics.py
COPY experiment_plan.py /app/experiment_plan.py
COPY latency_probe.py /app/latency_probe.py
COPY result_analysis.py /app/result_analysis.py
COPY extended_analysis.py /app/extended_analysis.py
COPY priority_ryu_controller.py /app/priority_ryu_controller.py
COPY config /app/config
COPY run_all.sh /app/run_all.sh
COPY scripts /app/scripts
COPY tests /app/tests

RUN chmod +x /app/run_all.sh /app/scripts/*.sh

WORKDIR /app

RUN python3 -B -m unittest discover -s /app/tests -v

RUN mkdir -p /app/results/raw /app/results/analysis /app/results/plots

ENTRYPOINT ["/app/run_all.sh"]
