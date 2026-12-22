#!/bin/bash
# run_after.sh PID[,PID...] command...: wait until all the given processes have exited, then run the command
pids=$1; shift
for pid in ${pids//,/ }; do
    while kill -0 "$pid" 2>/dev/null; do sleep 60; done
done
exec "$@"
