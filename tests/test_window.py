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


def test_the_dash_takes_the_column_out_of_a_free_x_axis(use_window):
    def steps(window):
        named(window, tkinter.Radiobutton, "CUSTOM XY").invoke()
        named(window, tkinter.Checkbutton, "FREE CHOOSE ANY COLUMN AS X or Y").invoke()
        # The lists of X1, X2 and X3 are the only ones with one choice (radiobutton).
        x1 = next(button for button in widgets(window, tkinter.Menubutton)
                  if button.nametowidget(button["menu"]).index("end") is not None
                  and button.nametowidget(button["menu"]).type(0) == "radiobutton")
        menu = x1.nametowidget(x1["menu"])
        empty = x1["text"]
        menu.invoke(1)
        assert x1["text"] != empty
        menu.invoke(0)
        assert x1["text"] == empty

    use_window(WITH_UNITS, steps)


@pytest.mark.parametrize("mode", ["STANDARD", "CUSTOM XY"])
@pytest.mark.parametrize("title", ["Manual Edit", "Manual Format"])
def test_the_manual_windows_open_change_mode_and_close_with_ok(use_window, title, mode):
    def steps(window):
        named(window, tkinter.Radiobutton, mode).invoke()
        named(window, tkinter.Button, title).invoke()
        manual = next(child for child in window.winfo_children() if isinstance(child, tkinter.Toplevel))
        assert manual.title() == title
        named(manual, tkinter.Radiobutton, "By File").invoke()
        named(manual, tkinter.Button, "Suggest Names").invoke()
        named(manual, tkinter.Button, "OK").invoke()
        assert not manual.winfo_exists()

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
