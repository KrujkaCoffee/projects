from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter


def write_report_sheet(
    sheet, headers, rows, widths, *, streaming=False, literal_text=False, date_column=None,
):
    """Write the shared report layout to a normal or write-only worksheet."""
    header_font = Font(bold=True, size=10, name="Arial")
    data_font = Font(size=10, name="Arial")
    header_alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    data_alignment = Alignment(wrap_text=True, vertical="top")
    thin = Side(style="thin", color="858585")
    border = Border(left=thin, top=thin, right=thin, bottom=thin)

    def format_cell(cell, column, is_header):
        cell.border = border
        if is_header:
            cell.font = header_font
            cell.alignment = header_alignment
        else:
            cell.font = data_font
            cell.alignment = data_alignment
            if column == date_column and type(cell.value) in (int, float):
                cell.number_format = "dd.mm.yyyy hh:mm:ss"
            else:
                cell.number_format = "@"
        if literal_text and isinstance(cell.value, str):
            cell.data_type = "s"
        return cell

    for column, width in enumerate(widths, 1):
        if width:
            sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = "A2"

    if streaming:
        # Match style IDs between month sheets, including months with no data.
        style_samples = [(None, 1, True), (None, 1, False)]
        if date_column is not None:
            style_samples.append((1, date_column, False))
        for value, column, is_header in style_samples:
            sample = format_cell(WriteOnlyCell(sheet, value=value), column, is_header)
            sheet.parent._cell_styles.add(sample._style)

    def write_row(row_number, values, is_header=False):
        if streaming:
            sheet.append(
                format_cell(WriteOnlyCell(sheet, value=value), column, is_header)
                for column, value in enumerate(values, 1)
            )
        else:
            for column, value in enumerate(values, 1):
                format_cell(sheet.cell(row=row_number, column=column, value=value), column, is_header)

    write_row(1, headers, is_header=True)
    last_row = 1
    for last_row, row in enumerate(rows, 2):
        write_row(last_row, row)
    if headers:
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{last_row}"
