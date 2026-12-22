# Environment of the visualisation job scripts (sourced by slurm/viz-*.slurm,
# which start in the visualization directory).

PY=/freya/ptmp/mpa/adutt/TRML/idefix-latest/idefix/test/HD/trml/trml/bin/python

# numpy's own thread pools stay at one thread: the parallelism is the workers
# and their numba threads.  The drivers are run directly rather than through
# srun, which would not inherit --cpus-per-task and would pin them to one core.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

# Node-local caches: numba's compiled renderer and matplotlib's font list are
# built on the node, not shared through the home directory with machines that
# have other fonts (Open Sans comes from fonts/, see vis_common.register_fonts).
SCRATCH=/tmp/${USER}-viz-${SLURM_JOB_ID:-$$}
mkdir -p "$SCRATCH/numba" "$SCRATCH/mpl"
export NUMBA_CACHE_DIR=$SCRATCH/numba MPLCONFIGDIR=$SCRATCH/mpl
trap 'rm -rf "$SCRATCH"' EXIT

echo "host $(hostname)  job ${SLURM_JOB_ID:-}  array task ${SLURM_ARRAY_TASK_ID:-}  $(date)"
