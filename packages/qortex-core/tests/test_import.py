def test_package_imports_and_has_a_version():
    import qortex_core

    assert qortex_core.__version__ == "0.1.0"
