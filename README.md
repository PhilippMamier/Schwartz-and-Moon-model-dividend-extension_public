## Schwartz-&-Moon Dividend Extension (Python)
**Primary script** → `code/1706_extended_schwartz_moon.py`
*Implements Schlosser & Ströbele (2019) + Ströbele (2017) extension.*

Folder guide
- `code/` – clean .py version (no spaces in filename)
- `notebooks/` – paired Jupyter files
- `docs/` – PDFs (papers)

---

## Recall Snapshot Decryption Helper

The repository now includes a Windows-friendly helper script,
`recall_snapshot_helper.py`, for anyone who wants to decrypt and package
Microsoft Recall snapshot exports without writing code. The GUI wraps the official
`RecallSnapshotsExport.exe` utility from Microsoft and adds:

* Folder pickers for the tool, exported data, and destination directory.
* Loading state + activity log so you can see progress and any errors.
* Optional ZIP packaging for quick uploads to Google AI Studio or ChatGPT.
* Optional PDF summary (requires `reportlab`) detailing file counts and sizes.
* Persistent settings so you only provide paths once per device.

### Running the helper directly (Python)
1. Install Python 3.10+ on Windows.
2. (Optional) install ReportLab for the PDF summary: `pip install reportlab`.
3. Download the official Microsoft tool from the Recall export folder where it is
   produced during snapshot export.
4. Place `recall_snapshot_helper.py` somewhere convenient and double-click it, or
   run `python recall_snapshot_helper.py` from a terminal.

### Building a one-click `.exe`
1. Install PyInstaller: `pip install pyinstaller`.
2. From a terminal in the repository folder run:
   ```bash
   pyinstaller --noconsole --onefile recall_snapshot_helper.py
   ```
3. The compiled executable will be created in `dist/Recall Snapshot Decryption Helper.exe`
   (rename as desired). Double-clicking it launches the GUI.

### Recommended workflow for Recall data
1. **Export** snapshots from Windows Recall (Settings → Privacy & security → Recall → Export).
2. **Decrypt** with this helper by pointing it to the exported folder and the Microsoft tool.
3. **Review** the decrypted images and JSON before sharing. Use the optional ZIP output for easy upload.
4. **Upload** selected files to an AI analysis service (e.g., Google AI Studio or ChatGPT with file upload).
   * Zip archives are accepted by Google AI Studio.
   * For privacy-sensitive content, keep data local or share only the portions you need analysed.
5. **Archive or delete** decrypted data when you’re done to maintain privacy.

For more detail about the Microsoft decryption tool, see the official documentation:
<https://learn.microsoft.com/en-us/windows/ai/recall/decrypt-exported-snapshots>
