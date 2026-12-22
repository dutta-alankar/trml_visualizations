#!/bin/bash -l
# Job name
#SBATCH -J viz-compare
# Standard output and error:
#SBATCH -o logs/slurm/%x.%A_%a.out
#SBATCH -e logs/slurm/%x.%A_%a.out
# Initial working directory:
#SBATCH -D /freya/ptmp/mpa/adutt/TRML/idefix-latest/idefix/test/HD/trml/python/visualization
#
#SBATCH --partition=p.24h
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=40
#SBATCH --mem=180G
#SBATCH --mail-type=none
#SBATCH --time=12:00:00
#SBATCH --array=0-2

# Comparison sets (make_compare.py: runs differing in Da, kappa, shear Mach
# number or resolution; stills and side-by-side slice movies, full and zoom),
# one part of the 26 sets per array task (vis_common.shard).  Up-to-date files
# are skipped, so resubmitting resumes.  Submit with
#   sbatch slurm/viz-compare.slurm
# WORKERS x THREADS should match the cores asked for above (a worker's 16
# movies are drawn by matplotlib on one core).

source slurm/viz-env.sh
WORKERS=${WORKERS:-6}
THREADS=${THREADS:-6}
PART=${SLURM_ARRAY_TASK_ID:-0}/${SLURM_ARRAY_TASK_COUNT:-1}

echo "$PY make_compare.py --shard $PART --workers $WORKERS --threads $THREADS"
$PY make_compare.py --shard "$PART" --workers "$WORKERS" --threads "$THREADS"
