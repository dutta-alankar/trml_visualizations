#!/bin/bash -l
# Job name
#SBATCH -J viz-slices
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
#SBATCH --time=09:00:00
#SBATCH --array=0-3

# Slice movies of every run (make_slice_movies.py: runs/.../slices_<theme>.mp4
# and the zoom slices_zoom_<theme>.mp4), one part of the run list per array
# task (vis_common.shard).  Up-to-date movies are skipped, so resubmitting
# resumes.  Submit with
#   sbatch slurm/viz-slices.slurm
# Each worker also drives four ffmpeg encoders of 4 threads (two variants x
# two themes); the matplotlib drawing is the bottleneck.

source slurm/viz-env.sh
WORKERS=${WORKERS:-12}
THREADS=${THREADS:-2}
PART=${SLURM_ARRAY_TASK_ID:-0}/${SLURM_ARRAY_TASK_COUNT:-1}

echo "$PY make_slice_movies.py --shard $PART --workers $WORKERS --threads $THREADS"
$PY make_slice_movies.py --shard "$PART" --workers "$WORKERS" --threads "$THREADS"
