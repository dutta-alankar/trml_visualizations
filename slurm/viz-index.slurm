#!/bin/bash -l
# Job name
#SBATCH -J viz-index
# Standard output and error:
#SBATCH -o logs/slurm/%x.%j.out
#SBATCH -e logs/slurm/%x.%j.out
# Initial working directory:
#SBATCH -D /freya/ptmp/mpa/adutt/TRML/idefix-latest/idefix/test/HD/trml/python/visualization
#
#SBATCH --partition=p.24h
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=40
#SBATCH --mem=180G
#SBATCH --mail-type=none
#SBATCH --time=00:45:00

# index.html and its thumbnails (make_index.py) once the other jobs are over:
#   sbatch --dependency=afterany:<job>:<job>... slurm/viz-index.slurm
# (it can as well be run by hand at any time: python make_index.py).

source slurm/viz-env.sh

echo "$PY make_index.py"
$PY make_index.py
