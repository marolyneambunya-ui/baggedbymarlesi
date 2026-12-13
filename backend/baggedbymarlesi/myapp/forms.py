from django import forms

from .product_import import MAX_CSV_BYTES, MAX_ZIP_BYTES


class BulkProductUploadForm(forms.Form):
    csv_file = forms.FileField(
        label='Product CSV',
        help_text='UTF-8 CSV with the columns listed below.',
    )
    images_zip = forms.FileField(
        label='Product images ZIP',
        required=False,
        help_text='Optional when every image_filename cell is blank. Maximum 50 MB.',
    )
    create_categories = forms.BooleanField(
        label='Create categories that do not exist yet',
        required=False,
        initial=True,
    )

    def clean_csv_file(self):
        uploaded = self.cleaned_data['csv_file']
        if uploaded.size > MAX_CSV_BYTES:
            raise forms.ValidationError('The CSV file must be 2 MB or smaller.')
        if not uploaded.name.lower().endswith('.csv'):
            raise forms.ValidationError('Choose a .csv file.')
        return uploaded

    def clean_images_zip(self):
        uploaded = self.cleaned_data.get('images_zip')
        if uploaded and uploaded.size > MAX_ZIP_BYTES:
            raise forms.ValidationError('The images ZIP must be 50 MB or smaller.')
        if uploaded and not uploaded.name.lower().endswith('.zip'):
            raise forms.ValidationError('Choose a .zip file.')
        return uploaded
