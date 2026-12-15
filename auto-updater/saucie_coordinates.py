#!/usr/bin/env python3

# Generate SAUCIE coordinates

from pathlib import Path
import sys

import pandas as pd
import subprocess
from tempfile import TemporaryDirectory

server_path = Path(__file__).resolve().parents[1] / "server"
sys.path.append(str(server_path))
from find_coordinates import load_encoder, project

from utils import set_read_only


def generate_saucie_coordinates(
        new_embeddings_filename,
        old_pmc_tsne_filename,
        updated_pmc_tsne_filename,
        tmp_plot_json_filename,
):
    """
    This function calculates the SAUCIE coordinates for each paper emebdding
    and then recalculates bins for each newly added paper.

    Parameters:
      * new_embeddings_filename: input file that contains embeddings of new papers
      * old_pmc_tsne_filename: input file that contains original paper-bin mapping
      * updated_pmc_tsne_filename: output file with updated paper-bin mapping
      * tmp_plot_json_filename: intermediate output JSON file with updated pmc landscape
    """

    new_papers_df = pd.read_csv(new_embeddings_filename, sep="\t")

    coordinates = project(new_papers_df[[f"feat_{i}" for i in range(300)]].values,
                          load_encoder())
    additions = pd.DataFrame(coordinates, columns=["dim1", "dim2"]).assign(
        document=new_papers_df.document.tolist(), journal=new_papers_df.journal.tolist()
    )
    landscape_df = pd.concat(
        [pd.read_csv(old_pmc_tsne_filename, sep="\t"), additions],
        sort=True, ignore_index=True,
    )

    # Keep the same ggplot2 binning algorithm in an isolated R process.
    with TemporaryDirectory() as tmp:
        points = Path(tmp, "points.tsv")
        bins = Path(tmp, "bins.tsv")
        landscape_df[["dim1", "dim2"]].to_csv(points, sep="\t", index=False)
        subprocess.run(
            ["Rscript", "--vanilla", Path(__file__).with_name("get_square_bins.R"), points, bins],
            check=True,
        )
        square_bin_plot_df = pd.read_csv(bins, sep="\t")

    # Iterate through the squares and assign bin_id to data
    square_iterator = enumerate(square_bin_plot_df.iterrows())
    mapped = []

    for idx, (row_idx, square_bin) in square_iterator:
        top_left = (square_bin["xmin"], square_bin["ymax"])
        bottom_right = (square_bin["xmax"], square_bin["ymin"])

        datapoints_df = landscape_df.query(
            f"dim1 > {top_left[0]} and dim1 < {bottom_right[0]}"
        ).query(f"dim2 < {top_left[1]} and dim2 > {bottom_right[1]}")

        mapped.append(datapoints_df.assign(squarebin_id=idx))

    mapped_data_df = pd.concat(mapped, ignore_index=True, sort=True)
    # Arrange columns in a fixed order:
    cols = ['dim1', 'dim2', 'journal', 'document', 'squarebin_id']
    mapped_data_df = mapped_data_df[cols]

    # Write updated pmc tsne file to disk
    mapped_data_df.to_csv(updated_pmc_tsne_filename, sep="\t", index=False)

    # Write plot file to disk in JSON format
    square_bin_plot_df.assign(
        bin_id=mapped_data_df.squarebin_id.unique().tolist()
    )[
        ["x", "y", "xmin", "xmax", "ymin", "ymax", "bin_id"]
    ].to_json(
        tmp_plot_json_filename,
        orient="records",
        lines=False
    )

    # Set output files read-only
    set_read_only(updated_pmc_tsne_filename)
    set_read_only(tmp_plot_json_filename)


# Test harness
if __name__ == "__main__":
    input_dir = "./data/current_run/input/"
    output_dir = "./data/current_run/output/"

    # Input files
    new_embeddings_filename = output_dir + "new_papers/embeddings.tsv"
    old_pmc_tsne_filename = input_dir + "pmc_tsne_square.tsv"

    # Output files
    updated_pmc_tsne_filename = output_dir + "pmc_tsne_square.tsv"
    tmp_plot_json_filename = output_dir + "pmc_plot_tmp.json"

    generate_saucie_coordinates(
        new_embeddings_filename,
        old_pmc_tsne_filename,
        updated_pmc_tsne_filename,
        tmp_plot_json_filename
    )
