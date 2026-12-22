#!/bin/bash -l
# Job name
#SBATCH -J viz-movies3d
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
#SBATCH --time=10:00:00
#SBATCH --array=0-31

# 3D movies (make_movies3d.py): array task K makes make_movies3d.tasks()[K],
# one registry item in one theme, its full movies or its zoom variants
# ((z - z_mid)/L in [-1.8, 1]), from one pass over the dumps:
#   python make_movies3d.py --list-tasks
# tasks 0-23 the full movies, 24-31 the single runs' zoom variants (the pairs
# have none: their standing boxes already show [-1.4, 1.1], and the zoom
# window would show them smaller).  Up-to-date movies are skipped, so resubmitting
# resumes (a task killed part-way restarts its unfinished movies).  Submit with
#   sbatch slurm/viz-movies3d.slurm
#   sbatch --array=2-3,24-25 slurm/viz-movies3d.slurm      # some tasks only
# At half speed (four frames per dump interval) an N = 256 single run takes
# ~5 h per theme and variant; the N <= 80 items 1-3 h.

source slurm/viz-env.sh
THREADS=${THREADS:-40}
K=${SLURM_ARRAY_TASK_ID:-0}

echo "$PY make_movies3d.py --task $K --threads $THREADS"
$PY make_movies3d.py --task "$K" --threads "$THREADS"
