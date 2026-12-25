"""Tests that open the main window and click on it, as the user does."""
import time
import tkinter
from tkinter import ttk

import pytest

import chroma_plot_gui

WITH_UNITS = "UV 1_280\t\tCond\t\nml\tmAU\tml\tmS/cm\n" + "\n".join(f"{i},0\t{i * 10},0\t{i},0\t{i},5" for i in range(10))
WITHOUT_UNITS = "Run:10_UV1_280nm\t\n" + "\n".join(f"{i},0\t{i * 10},0" for i in range(10))


def widgets(parent, kind):
    """The widgets of a kind inside parent, at any depth, but not the ones of the other windows."""
    found = []
    for child in parent.winfo_children():
        if not isinstance(child, (tkinter.Toplevel, tkinter.Menu)):
            found += ([child] if isinstance(child, kind) else []) + widgets(child, kind)
    return found


def named(parent, kind, text):
    """The widget of a kind inside parent with the text."""
    return next(widget for widget in widgets(parent, kind) if widget.cget("text") == text)


def open_tk():
    """tkinter.Tk(), tried again when it fails: on Windows, with many windows opened one after the other, it sometimes
    does not find its own files (auto.tcl). The program opens only one."""
    for _ in range(5):
        try:
            return tkinter.Tk()
        except tkinter.TclError:
            time.sleep(0.5)
    return tkinter.Tk()


@pytest.fixture
def use_window(tmp_path, monkeypatch):
    """A function that writes a file with the text in the Source folder, opens the main window, chooses that folder
    and calls steps(window) in place of the wait for the user. An error in a click fails the test."""
    def use(text, steps):
        (tmp_path / "run.asc").write_text(text, encoding="latin-1")
        errors = []

        def click(window):
            try:
                named(window, tkinter.Button, "Source:").invoke()
                steps(window)
                window.update()
            finally:
                window.destroy()

        monkeypatch.setattr(chroma_plot_gui, "Tk", open_tk)
        monkeypatch.setattr(tkinter.Tk, "mainloop", click)
        monkeypatch.setattr(tkinter.Tk, "report_callback_exception", lambda self, *error: errors.append(error[1]))
        monkeypatch.setattr(chroma_plot_gui.filedialog, "askdirectory", lambda: str(tmp_path))
        for name in ("showinfo", "showwarning"):
            monkeypatch.setattr(chroma_plot_gui.messagebox, name, lambda *args, **kwargs: None)
        chroma_plot_gui.create_interface()
        assert errors == []
    return use


def test_plot_saves_the_plot_of_the_file(use_window, tmp_path):
    def steps(window):
        named(window, tkinter.Button, "Destination:").invoke()
        named(window, tkinter.Button, "PLOT").invoke()

    use_window(WITH_UNITS, steps)
    assert (tmp_path / "run.png").exists() and (tmp_path / "run.pdf").exists()


def test_data_shows_the_first_rows_of_the_file_with_the_letters_and_the_headers(use_window):
    def steps(window):
        cells = next(iter(widgets(window, ttk.Treeview)))
        assert not cells["columns"]
        named(window, tkinter.Button, "▶ DATA VISUALIZATION").invoke()
        assert [cells.heading(column)["text"] for column in cells["columns"]][:2] == ["A: UV 1_280 ml", "B: mAU"]
        assert len(cells.get_children()) == 40

    use_window("UV 1_280\t\nml\tmAU\n" + "\n".join(f"{i},0\t{i},5" for i in range(50)), steps)


def test_import_options_read_the_folder_again_with_them(use_window):
    def steps(window):
        named(window, tkinter.Button, "Import Options").invoke()
        # The separator of the file is not found by itself: the report of the folder is open too.
        opened = next(child for child in window.winfo_children()
                      if isinstance(child, tkinter.Toplevel) and child.title() == "Import Options")
        named(opened, tkinter.Radiobutton, "Other").invoke()
        other = named(opened, tkinter.Radiobutton, "Other").master.pack_slaves()[-1]
        other.delete(0, "end")
        other.insert(0, "~")
        named(opened, tkinter.Button, "OK").invoke()
        assert any("280" in button["text"] for button in widgets(window, tkinter.Menubutton))

    use_window(WITH_UNITS.replace("\t", "~"), steps)


def test_refresh_reads_the_folder_again(use_window, tmp_path):
    def steps(window):
        (tmp_path / "run.asc").write_text(WITH_UNITS.replace("280", "254"), encoding="latin-1")
        named(window, tkinter.Button, "Refresh").invoke()
        assert any("254" in button["text"] for button in widgets(window, tkinter.Menubutton))

    use_window(WITH_UNITS, steps)


def test_axis_labels_show_the_defaults_and_can_be_edited_for_all_or_by_file(use_window):
    def steps(window):
        frame = next(label for label in widgets(window, tkinter.Label) if label["text"] == "X Label").master
        fields = widgets(frame, tkinter.Entry)

        def shown():
            return [field.get() for field in fields]

        assert shown() == ["Elution (mL)", "Absorbance 280nm (mAU)", "Conductivity (mS/cm)", ""]
        assert [field["state"] for field in fields] == ["normal"] * 3 + ["disabled"]
        fields[1].delete(0, "end")
        fields[1].insert(0, "My UV")
        named(window, tkinter.Button, "Axis Labels By File").invoke()
        by_file = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        x, y1, _, _ = widgets(by_file, tkinter.Entry)
        assert (x.get(), y1.get()) == ("Elution (mL)", "My UV")
        x.insert("end", " x")
        # Erased: it goes back to the default.
        y1.delete(0, "end")
        named(by_file, tkinter.Button, "OK").invoke()
        assert shown() == ["Elution (mL) x", "Absorbance 280nm (mAU)", "Conductivity (mS/cm)", ""]

    use_window(WITH_UNITS, steps)


def test_the_dash_takes_the_column_out_of_a_free_x_axis(use_window):
    def steps(window):
        named(window, tkinter.Radiobutton, "Any Columns as X or Y").invoke()
        # The lists of X1, X2 and X3 are the only ones with one choice (radiobutton).
        x1 = next(button for button in widgets(window, tkinter.Menubutton)
                  if button.nametowidget(button["menu"]).index("end") is not None
                  and button.nametowidget(button["menu"]).type(0) == "radiobutton")
        menu = x1.nametowidget(x1["menu"])
        assert x1["text"].startswith("UV 1_280 (ml)")
        menu.invoke(0)
        assert x1["text"].startswith("—")

    use_window(WITH_UNITS, steps)


def test_the_first_curve_of_a_free_y_axis_gives_its_x_column_which_can_be_changed(use_window):
    def steps(window):
        named(window, tkinter.Radiobutton, "Any Columns as X or Y").invoke()
        y1 = axis_buttons(window)[0]
        x1 = next(button for label in widgets(window, tkinter.Label) if label["text"] == "X1"
                  for button in label.master.winfo_children() if isinstance(button, tkinter.Menubutton))
        x_menu, y_menu = (button.nametowidget(button["menu"]) for button in (x1, y1))

        def click(menu, start):
            menu.invoke(next(i for i in range(1, menu.index("end") + 1) if menu.entrycget(i, "label").startswith(start)))

        # Without the curve that Y1 already has, and its x column.
        y_menu.invoke(0)
        x_menu.invoke(0)
        # The values of the conductivity: their header has only the unit.
        click(y_menu, "Col D (mS/cm)")
        assert x1["text"].startswith("Cond (ml)")
        # The second curve does not change it, and the user can.
        click(y_menu, "Col B (mAU)")
        assert x1["text"].startswith("Cond (ml)")
        click(x_menu, "UV 1_280 (ml)")
        assert x1["text"].startswith("UV 1_280 (ml)")

        def change_mode_and_come_back():
            for text in ("XY | XY Pair Curves", "Any Columns as X or Y"):
                named(window, tkinter.Radiobutton, text).invoke()

        # Only the curve with its own x column stays in Y1 when the mode changes; with none, X1 is empty.
        assert "Selected +1" in y1["text"]
        change_mode_and_come_back()
        assert y1["text"].startswith("Col B (mAU)") and "Selected +1" not in y1["text"]
        assert x1["text"].startswith("UV 1_280 (ml)")
        y_menu.invoke(0)
        change_mode_and_come_back()
        assert x1["text"].startswith("—")

    use_window(WITH_UNITS, steps)


def test_manual_curve_edit_of_the_free_columns_frees_the_fields_of_the_ones_in_a_y_axis(use_window):
    def steps(window):
        named(window, tkinter.Radiobutton, "Any Columns as X or Y").invoke()
        # Y1 has the values of the UV, and X1 their x column.
        named(window, tkinter.Button, "Manual Curve Edit").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))

        def row_of(axes):
            """The widgets of the row whose lists of axes (X, Y) show axes."""
            for row in range(1, 5):
                cells = sorted(manual_rows.grid_slaves(row=row), key=lambda cell: cell.grid_info()["column"])
                if tuple(cell["text"] for cell in cells if isinstance(cell, tkinter.Menubutton)) == axes:
                    return cells

        manual_rows = named(manual, tkinter.Label, "X Axes").master

        def states(cells):
            return [str(cell["state"]) for cell in cells if isinstance(cell, (tkinter.Entry, ttk.Combobox))]

        # A column has only its own unit, whether it is x or y.
        titles = [label["text"] for label in widgets(manual, tkinter.Label)]
        assert "Unit" in titles and "Y Unit" not in titles and "X Unit" not in titles
        # Name, Unit, Signal, Type, nm and Values/Fractions (off: the type is not Text).
        value, x = row_of(("—", "Y1")), row_of(("X1", "—"))
        assert states(value) == ["normal", "normal", "readonly", "readonly", "normal", "disabled"]
        assert states(x) == ["normal", "normal", "disabled", "disabled", "disabled", "disabled"]
        # Put in a y axis too, the x column is free.
        _, axes = (cell for cell in x if isinstance(cell, tkinter.Menubutton))
        axes.nametowidget(axes["menu"]).invoke(2)
        assert states(x)[2:4] == ["readonly", "readonly"]
        next(cell for cell in value if isinstance(cell, ttk.Combobox) and "Text" in cell["values"]).set("Text")
        assert states(value)[-1] == "normal"
        named(manual, tkinter.Button, "OK").invoke()
        assert not manual.winfo_exists()

    use_window(WITH_UNITS, steps)


@pytest.mark.parametrize("free_x", [False, True])
@pytest.mark.parametrize("title", ["Manual Curve Edit", "Manual Curve Format"])
def test_the_manual_windows_open_change_mode_and_close_with_ok(use_window, title, free_x):
    def steps(window):
        if free_x:
            named(window, tkinter.Radiobutton, "Any Columns as X or Y").invoke()
        named(window, tkinter.Button, title).invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        assert manual.title() == title
        named(manual, tkinter.Radiobutton, "File").invoke()
        named(manual, tkinter.Button, "Suggest Names").invoke()
        named(manual, tkinter.Button, "OK").invoke()
        assert not manual.winfo_exists()

    use_window(WITH_UNITS, steps)


def test_enable_of_manual_format_locks_the_curve_and_unmarks_its_option(use_window):
    def steps(window):
        named(window, tkinter.Button, "Manual Curve Format").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        # The UV, then the Cond.
        enable_all, uv, cond = widgets(manual, tkinter.Checkbutton)

        def states(box):
            fields = box.master.grid_slaves(row=box.grid_info()["row"])
            return {str(field["state"]) for field in fields if isinstance(field, ttk.Combobox)}

        cond.invoke()
        assert (states(uv), states(cond)) == ({"readonly"}, {"disabled"})
        # The Enable of the first title, unmarked as one is off, turns all of them on.
        enable_all.invoke()
        assert (states(uv), states(cond)) == ({"readonly"}, {"readonly"})
        cond.invoke()
        named(manual, tkinter.Button, "OK").invoke()
        option = named(window, tkinter.Checkbutton, "Plot Conductivity")
        assert option.getvar(str(option["variable"])) == False

    use_window(WITH_UNITS, steps)


@pytest.mark.parametrize("title", ["Manual Curve Edit", "Manual Curve Format"])
def test_the_box_of_a_file_turns_all_its_curves_off_and_on(use_window, title):
    def steps(window):
        named(window, tkinter.Button, title).invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        named(manual, tkinter.Radiobutton, "File").invoke()
        file = named(manual, tkinter.Checkbutton, "File: run.asc")
        # The UV, then the Cond.
        uv, cond = (box for box in widgets(manual, tkinter.Checkbutton) if not box["text"])

        def marked():
            return [bool(box.getvar(str(box["variable"]))) for box in (file, uv, cond)]

        cond.invoke()
        assert marked() == [True, True, False]
        file.invoke()
        assert marked() == [False, False, False]
        file.invoke()
        assert marked() == [True, True, True]
        if title == "Manual Curve Edit":
            # Reset Values makes the rows again, with the curves on as at the start.
            uv.invoke()
            named(manual, tkinter.Button, "Reset Values").invoke()
            file, uv, cond = (box for box in widgets(manual, tkinter.Checkbutton) if box["text"] != "Enable")
            assert [bool(box.getvar(str(box["variable"]))) for box in (file, uv, cond)] == [True, True, True]

    use_window(WITH_UNITS, steps)


def axis_buttons(window):
    """The buttons of the lists of Y1, Y2 and Y3."""
    return [next(button for button in label.master.winfo_children() if isinstance(button, tkinter.Menubutton))
            for name in ("Y1", "Y2", "Y3") for label in widgets(window, tkinter.Label) if label["text"] == name]


def axis_lists(window):
    """The texts of the buttons of the lists of Y1, Y2 and Y3."""
    return [button["text"] for button in axis_buttons(window)]


def test_the_lists_of_the_y_axes_start_with_the_curves_of_the_plot_and_change_them(use_window):
    def steps(window):
        def shown():
            return [text.split("   ")[0] for text in axis_lists(window)]

        def click(axis, position):
            button = axis_buttons(window)[axis - 1]
            button.nametowidget(button["menu"]).invoke(position)

        option = named(window, tkinter.Checkbutton, "Plot Conductivity")
        assert shown() == ["UV 1_280 (mAU)", "Cond (mS/cm)", "—"]
        # After "—" (none): the UV, then the conductivity. Out of its only axis, the conductivity is not plotted.
        click(2, 2)
        assert shown() == ["UV 1_280 (mAU)", "—", "—"]
        assert not int(option.getvar(str(option["variable"])))
        click(3, 2)
        assert shown() == ["UV 1_280 (mAU)", "—", "Cond (mS/cm)"]
        assert int(option.getvar(str(option["variable"])))
        # The same curve in two axes.
        click(2, 1)
        assert shown() == ["UV 1_280 (mAU)", "UV 1_280 (mAU)", "Cond (mS/cm)"]

    use_window(WITH_UNITS, steps)


def test_the_free_x_axis_has_the_same_curves_in_the_y_axes(use_window):
    def steps(window):
        option = named(window, tkinter.Checkbutton, "Plot Conductivity").master
        before = axis_lists(window)
        free = named(window, tkinter.Radiobutton, "Any Columns as X or Y")
        pairs = named(window, tkinter.Radiobutton, "XY | XY Pair Curves")
        # A second click on the same button changes nothing.
        for _ in range(2):
            free.invoke()
            assert [text.split("   ")[0] for text in axis_lists(window)] == ["Col B (mAU)", "Col D (mS/cm)", "—"]
            assert option.winfo_manager() == ""
        for _ in range(2):
            pairs.invoke()
            assert axis_lists(window) == before
            assert option.winfo_manager() == "pack"
        # What is changed with the free x axis stays: Y2 with no curve.
        free.invoke()
        y2 = axis_buttons(window)[1]
        y2.nametowidget(y2["menu"]).invoke(0)
        pairs.invoke()
        assert [text.split("   ")[0] for text in axis_lists(window)] == ["UV 1_280 (mAU)", "—", "—"]

    use_window(WITH_UNITS, steps)


def test_the_buttons_of_the_x_axis_keep_the_options_marked_before_a_folder_is_chosen(monkeypatch):
    marked = []

    def click(window):
        for text in ("Any Columns as X or Y", "XY | XY Pair Curves"):
            named(window, tkinter.Radiobutton, text).invoke()
        for text in ("Plot All Unique UV", "Plot Gradient", "Plot Conductivity", "Plot Fractions"):
            option = named(window, tkinter.Checkbutton, text)
            marked.append(bool(int(option.getvar(str(option["variable"])))))
        window.destroy()

    monkeypatch.setattr(chroma_plot_gui, "Tk", open_tk)
    monkeypatch.setattr(tkinter.Tk, "mainloop", click)
    chroma_plot_gui.create_interface()
    assert marked == [True] * 4


def test_manual_curve_edit_chooses_the_y_axis_of_a_curve(use_window):
    def steps(window):
        named(window, tkinter.Button, "Manual Curve Edit").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        boxes = widgets(manual, tkinter.Menubutton)
        assert sorted(box["text"] for box in boxes) == ["Y1", "Y2"]
        cond = next(box for box in boxes if box["text"] == "Y2")
        menu = cond.nametowidget(cond["menu"])
        # After "—" (none): Y1, Y2 and Y3.
        menu.invoke(1)
        assert cond["text"] == "Y1, Y2"
        menu.invoke(2)
        assert cond["text"] == "Y1"
        named(manual, tkinter.Button, "OK").invoke()
        assert [text.split("   ")[0] for text in axis_lists(window)] == ["UV 1_280 (mAU)", "—", "—"]
        frame = next(label for label in widgets(window, tkinter.Label) if label["text"] == "X Label").master
        assert [field.get() for field in widgets(frame, tkinter.Entry)][1:] == [
            "Absorbance 280nm (mAU) / Conductivity (mS/cm)", "", ""]

    use_window(WITH_UNITS, steps)


def test_the_type_of_manual_curve_edit_follows_the_fractions_and_can_be_chosen(use_window):
    def steps(window):
        def open_edit():
            named(window, tkinter.Button, "Manual Curve Edit").invoke()
            manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
            boxes = widgets(manual, ttk.Combobox)
            kind = next(box for box in boxes if box.get() in ("Conductivity", "Fraction"))
            types = [box for box in boxes if "Numeric" in box["values"]]
            return manual, kind, next(box for box in types if box.grid_info()["row"] == kind.grid_info()["row"])

        manual, kind, data_type = open_edit()
        pick = next(button for button in widgets(manual, tkinter.Button) if button["text"] == "Pick Values" and
                    button.grid_info()["row"] == kind.grid_info()["row"])
        assert (data_type.get(), pick["state"]) == ("Numeric", "disabled")
        kind.set("Fraction")
        assert (data_type.get(), pick["state"]) == ("Text", "normal")
        kind.set("Conductivity")
        assert (data_type.get(), pick["state"]) == ("Numeric", "disabled")
        # Pick Values is on with the type Text, whatever the curve is.
        data_type.set("Text")
        assert pick["state"] == "normal"
        # The type chosen after the kind is the one that counts.
        kind.set("Fraction")
        data_type.set("Numeric")
        named(manual, tkinter.Button, "OK").invoke()
        manual, kind, data_type = open_edit()
        assert (kind.get(), data_type.get()) == ("Fraction", "Numeric")
        named(manual, tkinter.Button, "OK").invoke()
        # What is chosen in Manual Curve Format is in Manual Curve Edit.
        named(window, tkinter.Button, "Manual Curve Format").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        types = [box for box in widgets(manual, ttk.Combobox) if "Text" in box["values"]]
        assert [box.get() for box in types] == ["Numeric", "Numeric"]
        for box in types:
            box.set("Text")
            box.event_generate("<<ComboboxSelected>>")
        named(manual, tkinter.Button, "OK").invoke()
        assert open_edit()[2].get() == "Text"

    use_window(WITH_UNITS, steps)


@pytest.mark.parametrize("chosen, warned", [("ml", True), ("min", False)])
def test_manual_curve_edit_chooses_the_x_unit_and_warns_of_the_curves_left_out(use_window, monkeypatch, chosen, warned):
    def steps(window):
        warnings = []
        monkeypatch.setattr(chroma_plot_gui.messagebox, "showwarning", lambda title, text, **_: warnings.append(text))
        named(window, tkinter.Button, "Manual Curve Edit").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        fields = [field for field in widgets(manual, tkinter.Entry) if field.get() == "ml"]
        box = next(field for field in fields if isinstance(field, ttk.Combobox))
        # The x unit of the UV, then the one of the Cond.
        _, cond = (field for field in fields if field is not box)
        cond.delete(0, "end")
        cond.insert(0, "min")
        box.tk.call(str(box["postcommand"]))
        assert box["values"][:2] == ("ml", "min")
        box.set(chosen)
        named(manual, tkinter.Button, "OK").invoke()
        assert any(isinstance(field, ttk.Combobox) and field.get() == chosen for field in widgets(window, ttk.Combobox))
        assert [text.splitlines()[1:] for text in warnings] == ([["run.asc: Cond ml (min)"]] if warned else [])

    use_window(WITH_UNITS, steps)


def mark_selected(window, title):
    """Mark the "Show Selected" of the row of the button title, e.g. "Mark Selected Format"."""
    named(named(window, tkinter.Button, title).master, tkinter.Checkbutton, "Show Selected").invoke()


def test_each_format_is_on_only_with_its_selected_and_keeps_what_was_chosen(use_window):
    def open_window(window):
        named(window, tkinter.Button, "Mark Selected Format").invoke()
        return next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))

    def steps(window):
        buttons = [named(window, tkinter.Button, title) for title in ("Name Selected Format", "Mark Selected Format")]
        assert [button["state"] for button in buttons] == ["disabled", "disabled"]
        mark_selected(window, "Mark Selected Format")
        assert [button["state"] for button in buttons] == ["disabled", "normal"]
        opened = open_window(window)
        named(opened, tkinter.Radiobutton, "Dots").invoke()
        named(opened, tkinter.Button, "OK").invoke()
        dots = named(open_window(window), tkinter.Radiobutton, "Dots")
        assert dots.getvar(str(dots["variable"])) == "point"

    use_window(WITH_UNITS, steps)


def test_choose_fractions_puts_the_marked_ones_in_the_field(use_window):
    text = "UV 1_280\t\tFraction\t\nml\tmAU\tml\tFraction\n" + "\n".join(
        f"{i},0\t{i * 10},0\t{i},0\t{name}" for i, name in enumerate(("1", "2", "3", '"Waste"')))

    def steps(window):
        named(window, tkinter.Checkbutton, "Show Selected").invoke()
        choose = named(window, tkinter.Button, "Pick Fractions")
        field = next(widget for widget in choose.master.winfo_children() if isinstance(widget, tkinter.Entry))
        choose.invoke()
        opened = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        deselect, = widgets(opened, tkinter.Checkbutton)
        values, = widgets(opened, ttk.Treeview)

        def shown():
            return [values.item(row, "text") for row in values.get_children()]

        # Of the fractions 2, 3, 4 and 5 of the field, the file has two.
        assert shown() == ["☐ 1", "☑ 2", "☑ 3", "☐ Waste"]
        # A click on the first name, then on the second one.
        for index in (0, 1):
            window.update()
            x, y, _, _ = values.bbox(index)
            values.event_generate("<Button-1>", x=x + 2, y=y + 2)
            values.event_generate("<ButtonRelease-1>", x=x + 2, y=y + 2)
        window.update()
        assert shown() == ["☑ 1", "☐ 2", "☑ 3", "☐ Waste"]

        def marked():
            return [text.startswith("☑") for text in shown()]

        # Marked at the start, Deselect Non-Fractions leaves the Waste out of Select All.
        named(opened, tkinter.Button, "Select All").invoke()
        assert marked() == [True, True, True, False]
        deselect.invoke()
        named(opened, tkinter.Button, "Select All").invoke()
        assert marked() == [True, True, True, True]
        deselect.invoke()
        named(opened, tkinter.Button, "OK").invoke()
        assert field.get() == "1,2,3"

    use_window(text, steps)


def test_the_fractions_of_manual_curve_edit_are_shown_in_the_main_window(use_window):
    text = "UV 1_280\t\tFraction\t\nml\tmAU\tml\tFraction\n" + "\n".join(
        f"{i},0\t{i * 10},0\t{i},0\t{i + 1}" for i in range(5))

    def steps(window):
        title = next(button for button in widgets(window, tkinter.Button) if "FRACTIONS" in button["text"])
        assert title.winfo_manager() == "grid"
        window.update()
        blocks = [button for button in widgets(window, tkinter.Button) if button["text"][:1] in ("▶", "▼")]
        assert [button["text"][2:] for button in sorted(blocks, key=lambda button: button.winfo_rooty())] == [
            "PLOT OPTIONS", "GRAPHIC AXES", "FRACTIONS", "FORMAT", "TEXT VALUES", "DATA VISUALIZATION"]
        main_field = next(widget for widget in named(window, tkinter.Button, "Pick Fractions").master.winfo_children()
                          if isinstance(widget, tkinter.Entry))
        named(window, tkinter.Button, "Manual Curve Edit").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        # Only the fraction curve has its field on, with the fractions of the main window.
        field = next(entry for entry in widgets(manual, tkinter.Entry) if entry.get() == "2,3,4,5")
        assert str(field["state"]) == "normal"
        next(button for button in widgets(manual, tkinter.Button)
             if button["text"] == "Pick Values" and button["state"] == "normal").invoke()
        picker = next(child for child in window.winfo_children()
                      if isinstance(child, tkinter.Toplevel) and child.title() == "Pick Fractions")
        window.update()
        values, = widgets(picker, ttk.Treeview)
        x, y, _, _ = values.bbox(0)
        values.event_generate("<Button-1>", x=x + 2, y=y + 2)
        named(picker, tkinter.Button, "OK").invoke()
        # "Manual Curve Edit" keeps the main window waiting.
        assert window.grab_current() == manual
        named(manual, tkinter.Button, "OK").invoke()
        assert main_field.get() == "1,2,3,4,5"

    use_window(text, steps)


def test_the_fractions_and_the_other_curves_of_text_have_their_own_selected_values(use_window, monkeypatch):
    text = "UV 1_280\t\tFraction\t\tPhase\t\nml\tmAU\tml\tFraction\tml\tPhase\n" + "\n".join(
        f"{i},0\t{i * 10},0\t{i},0\t{i + 1}\t{i},0\t{name}" for i, name in enumerate(("Wash", "Elution", "Strip")))
    configs = []
    monkeypatch.setattr(chroma_plot_gui, "check_and_process_files_to_plot",
                        lambda cfg, source, destination, table: configs.append((cfg, table)) or ([], []))

    def steps(window):
        named(window, tkinter.Button, "Destination:").invoke()
        named(window, tkinter.Button, "Manual Curve Format").invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        # The type of the last curve, Phase.
        phase = [box for box in widgets(manual, ttk.Combobox) if "Text" in box["values"]][-1]
        phase.set("Text")
        phase.event_generate("<<ComboboxSelected>>")
        named(manual, tkinter.Button, "OK").invoke()

        pick = named(window, tkinter.Button, "Pick Values")
        # "Show Selected" of the names, in the same frame as the field.
        next(box for box in widgets(pick.master.master, tkinter.Checkbutton) if box["text"] == "Show Selected").invoke()
        pick.invoke()
        picker = next(child for child in window.winfo_children()
                      if isinstance(child, tkinter.Toplevel) and child.title() == "Pick Values")
        values, = widgets(picker, ttk.Treeview)
        assert [values.item(row, "text") for row in values.get_children()] == ["☐ Wash", "☐ Elution", "☐ Strip"]
        named(picker, tkinter.Button, "Select All").invoke()
        named(picker, tkinter.Button, "OK").invoke()
        named(window, tkinter.Button, "PLOT").invoke()
        (cfg, table), = configs
        assert (cfg.frac_names_selected, cfg.text_options["frac_names_selected"]) == (False, True)
        assert list(table["user_selected_fractions"]) == ["", "2,3,4,5", "Wash,Elution,Strip"]

    use_window(text, steps)


def test_another_unit_in_marks_format_puts_its_default_value_in_the_field(use_window):
    def steps(window):
        mark_selected(window, "Mark Selected Format")
        named(window, tkinter.Button, "Mark Selected Format").invoke()
        opened = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        # The bars, the line and the dots, in this order; an Entry that is not a Combobox (which is an Entry too).
        boxes = widgets(opened, ttk.Combobox)
        fields = [field for field in widgets(boxes[0].master, tkinter.Entry) if not isinstance(field, ttk.Combobox)]
        assert [(field.get(), box.get()) for field, box in zip(fields, boxes)] == [("80", "%"), ("1", "pt"), ("3", "pt")]
        for box, unit in zip(boxes, ("pt", "%", "%")):
            box.set(unit)
            box.event_generate("<<ComboboxSelected>>")
        window.update()
        assert [field.get() for field in fields] == ["10", "10", "50"]

    use_window(WITH_UNITS, steps)


def test_marks_format_locks_the_sizes_that_are_not_of_the_drawing_chosen(use_window):
    def steps(window):
        mark_selected(window, "Mark Selected Format")
        named(window, tkinter.Button, "Mark Selected Format").invoke()
        opened = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        boxes = widgets(opened, ttk.Combobox)
        for drawing, states in (("Bar", ["readonly", "disabled", "disabled"]),
                                ("Line", ["disabled", "readonly", "disabled"]),
                                ("Dots", ["disabled", "disabled", "readonly"])):
            named(opened, tkinter.Radiobutton, drawing).invoke()
            assert [str(box["state"]) for box in boxes] == states

    use_window(WITH_UNITS, steps)


@pytest.mark.parametrize("text, unit, box_state, button_state, marked", [
    (WITH_UNITS, "ml", "readonly", "normal", False),
    # With no unit in the files, the box is locked on "—" and "Correct All X Units To" is marked and locked.
    (WITHOUT_UNITS, "—", "disabled", "disabled", True),
])
def test_the_fields_of_the_x_unit_follow_the_units_of_the_folder(use_window, text, unit, box_state, button_state,
                                                                 marked):
    def steps(window):
        button = named(window, tkinter.Checkbutton, "Correct All X Units To")
        box = next(widget for widget in button.master.winfo_children() if isinstance(widget, ttk.Combobox))
        assert (box.get(), str(box["state"])) == (unit, box_state)
        assert (button["state"], button.getvar(str(button["variable"]))) == (button_state, marked)

    use_window(text, steps)
