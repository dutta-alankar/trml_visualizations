#!/bin/bash -l
# Job name
#SBATCH -J viz-stills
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
#SBATCH --time=03:00:00
#SBATCH --array=0-3

# Stills of every run (make_run_stills.py: slices, 3D looks, time series, both
# themes), one part of the run list per array task (vis_common.shard: the parts
# are fixed by the run list, so tasks never overlap).  Up-to-date files are
# skipped (vis_common.up_to_date: of the stills made before 21 Dec only those
# naming the passive scalar are made again), so resubmitting resumes.  Submit with
#   sbatch slurm/viz-stills.slurm
# WORKERS x THREADS should match the cores asked for above.  A worker holds
# ~25 GB on an N = 256 run, < 1 GB at N = 40.

source slurm/viz-env.sh
WORKERS=${WORKERS:-8}
THREADS=${THREADS:-5}
PART=${SLURM_ARRAY_TASK_ID:-0}/${SLURM_ARRAY_TASK_COUNT:-1}

echo "$PY make_run_stills.py --shard $PART --workers $WORKERS --threads $THREADS"
$PY make_run_stills.py --shard "$PART" --workers "$WORKERS" --threads "$THREADS"
