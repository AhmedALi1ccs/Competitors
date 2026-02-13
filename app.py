import streamlit as st
import pandas as pd
import io
from datetime import datetime, timedelta


def load_and_validate_csv(uploaded_file):
    """
    Load CSV file and validate it has the required column.

    Args:
        uploaded_file: Streamlit uploaded file object

    Returns:
        tuple: (DataFrame or None, error_message or None)
    """
    try:
        df = pd.read_csv(uploaded_file)

        # Check if required columns exist
        required_columns = ["Owner Name 1", "Sale Date"]
        missing_columns = [col for col in required_columns if col not in df.columns]

        if missing_columns:
            return (
                None,
                f"Required columns missing: {missing_columns}. Available columns: {list(df.columns)}",
            )

        return df, None
    except Exception as e:
        return None, f"Error reading CSV file: {str(e)}"


def parse_date(date_str):
    """
    Parse date string using multiple possible formats.

    Args:
        date_str: Date string to parse

    Returns:
        datetime: Parsed datetime or NaT if parsing fails
    """
    # Define common date formats to try
    date_formats = [
        "%m/%d/%Y %I:%M:%S %p",  # e.g., "3/31/2022 12:00:00 AM"
        "%m/%d/%Y %H:%M",  # e.g., "06/06/2016 0:00"
        "%m/%d/%Y %H:%M:%S",  # e.g., "06/06/2016 00:00:00"
        "%m/%d/%Y",  # e.g., "06/06/2016"
        "%Y-%m-%d %H:%M:%S",  # ISO format with time
        "%Y-%m-%d",  # ISO format without time
    ]

    for fmt in date_formats:
        try:
            return datetime.strptime(date_str, fmt)
        except (ValueError, TypeError):
            continue
    return pd.NaT  # Return NaT if all formats fail


def filter_dataframe(df, target_owners):
    """
    Filter DataFrame to keep only rows with specified owner names and recent sale dates.
    Now case-insensitive for owner names.

    Args:
        df: Input DataFrame
        target_owners: List of owner names to keep (case-insensitive)

    Returns:
        tuple: (filtered_df, original_count, owner_filtered_count, final_filtered_count, date_info)
    """
    original_count = len(df)

    # Create normalized versions for case-insensitive comparison
    normalized_targets = [name.strip().lower() for name in target_owners]

    # First filter by owner names (case-insensitive)
    # Convert to string and normalize for comparison
    owner_series = df["Owner Name 1"].astype(str).str.strip().str.lower()
    owner_mask = owner_series.isin(normalized_targets)

    owner_filtered_df = df[owner_mask].copy()
    owner_filtered_count = len(owner_filtered_df)

    if owner_filtered_count == 0:
        return (
            owner_filtered_df,
            original_count,
            owner_filtered_count,
            0,
            "No data to filter by date",
        )

    # Convert Sale Date using multi-format parser
    try:
        owner_filtered_df["Sale Date"] = owner_filtered_df["Sale Date"].apply(
            parse_date
        )
    except Exception as e:
        return (
            owner_filtered_df,
            original_count,
            owner_filtered_count,
            owner_filtered_count,
            f"Error parsing dates: {str(e)}",
        )

    # Calculate date range (last month from today)
    today = datetime.now()
    one_month_ago = today - timedelta(days=900)

    # Filter by date (last month)
    date_filtered_df = owner_filtered_df[
        (owner_filtered_df["Sale Date"] >= one_month_ago)
        & (owner_filtered_df["Sale Date"] <= today)
    ].copy()

    final_filtered_count = len(date_filtered_df)

    date_info = {
        "today": today.strftime("%Y-%m-%d"),
        "one_month_ago": one_month_ago.strftime("%Y-%m-%d"),
        "invalid_dates": owner_filtered_df["Sale Date"].isna().sum(),
    }

    return (
        date_filtered_df,
        original_count,
        owner_filtered_count,
        final_filtered_count,
        date_info,
    )


def convert_df_to_csv(df):
    """
    Convert DataFrame to CSV string for download.

    Args:
        df: DataFrame to convert

    Returns:
        str: CSV string
    """
    return df.to_csv(index=False)


def main():
    """Main Streamlit application."""
    st.title("CSV Owner Name Filter")
    st.write(
        "Upload a CSV file to filter rows based on 'Owner Name 1' column and Sale Date (last month only)"
    )

    # Define target owner names (any case)
    target_owners = [
        "HEELS HOMES LTD",
        "KP HOMES LLC",
        "COGS ULTD LLC",
        "OASIS HOME BUYERS LLC",
        "LEGACY HOME INVESTMENTS LLC",
    ]

    # Display the filter criteria
    st.subheader("Filter Criteria")

    # Calculate and display date range
    today = datetime.now()
    one_month_ago = today - timedelta(days=30)

    st.write("**Owner Name Filter:**")
    st.write(
        "Keep only rows where 'Owner Name 1' matches one of these values (case-insensitive):"
    )
    for owner in target_owners:
        st.write(f"• {owner}")

    st.write("**Date Filter:**")
    st.write(
        f"Keep only rows with Sale Date from {one_month_ago.strftime('%Y-%m-%d')} to {today.strftime('%Y-%m-%d')} (last 30 days)"
    )

    # File upload
    uploaded_file = st.file_uploader("Choose a CSV file", type="csv")

    if uploaded_file is not None:
        # Load and validate CSV
        df, error = load_and_validate_csv(uploaded_file)

        if error:
            st.error(error)
            return

        st.success(
            f"CSV file loaded successfully! ({len(df)} rows, {len(df.columns)} columns)"
        )

        # Show original data preview
        st.subheader("Original Data Preview")
        st.write(f"First 5 rows of the original data:")
        st.dataframe(df.head())

        # Filter the data
        (
            filtered_df,
            original_count,
            owner_filtered_count,
            final_filtered_count,
            date_info,
        ) = filter_dataframe(df, target_owners)

        # Show filtering results
        st.subheader("Filtering Results")
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Original Rows", original_count)
        with col2:
            st.metric("After Owner Filter", owner_filtered_count)
        with col3:
            st.metric("After Date Filter", final_filtered_count)
        with col4:
            total_removed = original_count - final_filtered_count
            st.metric("Total Removed", total_removed)

        # Show date filtering info
        if isinstance(date_info, dict):
            st.info(f"Date range: {date_info['one_month_ago']} to {date_info['today']}")
            if date_info["invalid_dates"] > 0:
                st.warning(
                    f"Found {date_info['invalid_dates']} rows with invalid/missing dates after owner filtering"
                )
        elif isinstance(date_info, str):
            st.warning(date_info)

        if final_filtered_count > 0:
            # Show filtered data preview
            st.subheader("Filtered Data Preview")
            st.write(f"First 10 rows of filtered data:")
            st.dataframe(filtered_df.head(10))

            # Show unique owner names in filtered data
            unique_owners = filtered_df["Owner Name 1"].unique()
            st.subheader("Final Results Summary")

            col1, col2 = st.columns(2)

            with col1:
                st.write("**Owner Names Found:**")
                for owner in unique_owners:
                    count = len(filtered_df[filtered_df["Owner Name 1"] == owner])
                    st.write(f"• {owner}: {count} rows")

            with col2:
                st.write("**Date Range of Final Data:**")
                if len(filtered_df) > 0 and "Sale Date" in filtered_df.columns:
                    min_date = filtered_df["Sale Date"].min()
                    max_date = filtered_df["Sale Date"].max()
                    st.write(
                        f"• Earliest: {min_date.strftime('%Y-%m-%d') if pd.notna(min_date) else 'N/A'}"
                    )
                    st.write(
                        f"• Latest: {max_date.strftime('%Y-%m-%d') if pd.notna(max_date) else 'N/A'}"
                    )

            # Download button for filtered data
            csv_data = convert_df_to_csv(filtered_df)
            st.download_button(
                label="Download Filtered CSV",
                data=csv_data,
                file_name=f"filtered_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )
        else:
            st.warning(
                "No rows match both the owner name and date criteria. The filtered dataset is empty."
            )
            if owner_filtered_count > 0:
                st.info(
                    f"Note: {owner_filtered_count} rows matched the owner criteria, but none had sale dates within the last month."
                )

    else:
        st.info("Please upload a CSV file to begin filtering.")


if __name__ == "__main__":
    main()
