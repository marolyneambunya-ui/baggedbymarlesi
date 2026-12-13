# Product image folder

Place your own product photos in this folder using the filenames in
`../products.csv` (for example, `sanaa-everyday-tote.jpg`). If Windows adds an
extra extension and the ZIP contains `sanaa-everyday-tote.jpg.jpg`, the
importer recognizes it and saves it with the CSV filename. The sample CSV does
not include stock photography; replace the sample image names if your photos
use different filenames.

Select all image files in this folder and create a ZIP file. You may also keep
subfolders inside the ZIP: the importer matches the filename, not the folder.
Use JPG, PNG, or WEBP images, up to 15 MB each. Avoid duplicate filenames.

In Django Admin choose **Products → Bulk upload CSV + images**, select
`products.csv` and your ZIP, then choose **Validate and import**. Missing images,
invalid rows and duplicate products are reported before any products are
created. The import never updates or deletes existing products.
