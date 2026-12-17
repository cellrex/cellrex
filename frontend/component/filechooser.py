from pathlib import Path
from typing import Optional

import streamlit as st
from core.utils import get_request


def sticky_file_component(search_path: str = "upload") -> Optional[Path]:
    # The keyed container gets the stable CSS class "st-key-sticky_file_header".
    # Only its direct wrapper is made sticky, so the selectbox and the divider
    # move as one block (previously several nested elements were each sticky,
    # letting scrolled content slip between the divider and the selectbox).
    header = st.container(key="sticky_file_header")
    header_con = header.empty()

    st.html(
        """
    <style>
        div:has(> .st-key-sticky_file_header) {
            position: sticky;
            top: 3.75rem;  /* height of Streamlit's top toolbar */
            z-index: 999;
            /* follow the active light/dark theme (Streamlit default backgrounds) */
            background-color: light-dark(rgb(255, 255, 255), rgb(23, 22, 20));
            padding-bottom: 0.75rem;
            border-bottom: 1.5px solid rgb(255, 75, 75);
        }
    </style>
        """
    )

    # Get the list of files in the upload folder
    result_filelist = get_request("filemanagement", "filelist", "upload")

    match result_filelist.status_code:
        case 200:
            chosen_file = header_con.selectbox(
                "Select file for which to specify metadata.",
                options=result_filelist.json()["data"],
            )

            return Path(chosen_file)
        case 404:
            header_con.warning(
                "No file found in the upload folder. Please also check for supported filetypes. "
                "Upload all files to the upload folder.",
                icon="⚠️",
            )
            return None
        case _:
            header_con.error(
                f"An error occurred while fetching the file list. Error code: {result_filelist.status_code}",
                icon="⚠️",
            )
            return None
