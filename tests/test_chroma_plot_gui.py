import chroma_plot_gui
import plotting


def test_interface_lives_in_gui_module():
    # The window code is in chroma_plot_gui.py; plotting.py only reads and plots.
    assert callable(chroma_plot_gui.create_interface)
    assert callable(chroma_plot_gui.main)
    assert not hasattr(plotting, "create_interface")
