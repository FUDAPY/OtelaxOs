# Otelax OS - Anaconda Kickstart (netinstall via bootc from GHCR)
# Language, keyboard, timezone, disk partitioning and user account are left
# interactive so the user configures them in Anaconda.
# No %packages section is used because the bootc OCI image provides the full OS.

bootc --source-imgref=registry:ghcr.io/fudapy/otelaxos:stable --target-imgref=ghcr.io/fudapy/otelaxos:stable
