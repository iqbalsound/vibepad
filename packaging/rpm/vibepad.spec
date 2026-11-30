Name:           vibepad
Version:        3.0.0
Release:        1%{?dist}
Summary:        Modern sleek text and rich-document editor

License:        MIT
URL:            https://github.com/iqbalsound/vibepad
BuildArch:      noarch

Requires:       python3
Requires:       python3-tkinter
Recommends:     python3-pillow
Recommends:     python3-pillow-tk
Recommends:     libnotify
Recommends:     xclip

%description
VibePad 3.0.0 is a lightweight, modern, sleek rounded text and rich-document
editor built with Python and Tkinter. It features multi-tab editing, live spell
checking, timed desktop notifications for highlighted text, clipboard image &
RTF table support, CLI command highlighting, and automatic language/config detection.

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}%{_bindir}
mkdir -p %{buildroot}%{_datadir}/vibepad/vibepad_core
mkdir -p %{buildroot}%{_datadir}/vibepad/assets
mkdir -p %{buildroot}%{_datadir}/applications
mkdir -p %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
mkdir -p %{buildroot}%{_datadir}/icons/hicolor/256x256/apps
mkdir -p %{buildroot}%{_docdir}/vibepad

install -m 0755 %{_sourcedir}/vibepad.py %{buildroot}%{_bindir}/vibepad
install -m 0644 %{_sourcedir}/vibepad_core/*.py %{buildroot}%{_datadir}/vibepad/vibepad_core/
install -m 0644 %{_sourcedir}/assets/vibepad.png %{buildroot}%{_datadir}/vibepad/assets/vibepad.png
install -m 0644 %{_sourcedir}/packaging/debian/vibepad.desktop %{buildroot}%{_datadir}/applications/vibepad.desktop
install -m 0644 %{_sourcedir}/assets/vibepad.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/vibepad.svg
install -m 0644 %{_sourcedir}/assets/vibepad.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/vibepad.png
install -m 0644 %{_sourcedir}/README.md %{buildroot}%{_docdir}/vibepad/README.md
install -m 0644 %{_sourcedir}/LICENSE %{buildroot}%{_docdir}/vibepad/LICENSE

%files
%license %{_docdir}/vibepad/LICENSE
%doc %{_docdir}/vibepad/README.md
%{_bindir}/vibepad
%{_datadir}/vibepad/vibepad_core/*.py
%{_datadir}/vibepad/assets/vibepad.png
%{_datadir}/applications/vibepad.desktop
%{_datadir}/icons/hicolor/scalable/apps/vibepad.svg
%{_datadir}/icons/hicolor/256x256/apps/vibepad.png

%changelog
* Sun Nov 29 2026 Iqbal Uddin Khan <iqbalsound@yahoo.com> - 3.0.0-1
- Release VibePad 3.0.0 with sleek rounded window UI, custom squircle icon, spell checker, timed text alerts, RTF tables, image paste, command highlighting, and language/config detection.
