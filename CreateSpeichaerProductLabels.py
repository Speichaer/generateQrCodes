import csv
import io
import qrcode
import os
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Spacer, KeepTogether, PageBreak, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
import PIL


# # # DEFINE VARS # # #
csv_file = "erloese_2025-11-12-21-03-26.csv"
pdf_file = "result.pdf"
maw_logo = "maw_logo.png"
speichaer_qr_url = "https://shop.speichaer.ch/shop/product/{0}"
per_piece_string = "Am Stück"
per_piece_target_string = "Preis pro Stück"
per_weight_target_string = "Preis pro kg"
square_frame_size = 280
print_only_first_ten = False
each_label_on_new_page = False
only_add_if_active = False
# # # # # # # # # # # # # # # #


def generate_qr_codes(_url):
    # Generate QR code in memory
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")

    # Open logo and resize it
    logo = PIL.Image.open(maw_logo)
    logo_size = 100
    logo.thumbnail((logo_size, logo_size))

    # Calculate position for the logo (centered)
    qr_width, qr_height = qr_img.size
    pos = ((qr_width - logo_size) // 2, (qr_height - logo_size) // 2)

    # Paste logo onto QR
    qr_img.paste(logo, pos, mask=logo if logo.mode == "RGBA" else None)

    # Save QR code to a bytes buffer
    _buf = io.BytesIO()
    qr_img.save(_buf, format="PNG")
    _buf.seek(0)
    return _buf

class Product:
    def __init__(self, row):
        self.name = row["\ufeffName"]
        # internal speichaer Code, e.g. CL01
        self.code = row["Code"]
        # Am Stück vs. nach Gewicht
        self.__set_sold_by(row["Verkauft"])
        # supplier
        self.supplier = row["Lieferant"]
        # is currently active
        self.__map_active(row["Verfügbar"])

    def __set_sold_by(self, sold_per_string):
        self.sold_per_piece = sold_per_string == per_piece_string
        self.sold_per_as_string = per_piece_target_string if sold_per_string == per_piece_string else per_weight_target_string

    def __map_active(self, active_string):
        self.active = True if active_string == "Aktiv" else False

    def get_content_for_pdf(self):
        # Step 3: Build the QR code URL
        url = speichaer_qr_url.format(self.code)
        image_buffer = generate_qr_codes(url)

        # collect content
        _content = [
            Spacer(1, 20),
            Paragraph(self.name, centered_name_style),
            Image(image_buffer, width=50 * mm, height=50 * mm),
            Paragraph(self.sold_per_as_string, centered_label_style),
            Paragraph(self.code, centered_code_style)
        ]

        if len(self.supplier) > 1:
            _content.append(Paragraph("<i>Lieferant: " + self.supplier + "</i>", supplier_style))
        return _content

class Frame:
    @staticmethod
    def fill_with_content(content):
        frame_table = Table(
            [[content]],  # single cell
            colWidths=[square_frame_size],  # make sure it's square
            rowHeights=[square_frame_size]
        )

        # Add black border around the cell
        frame_table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 2, colors.black),  # outer border
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),  # center vertically
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),  # center horizontally
        ]))
        return frame_table


# Step 1: Read CSV into dictionary
products = []
with open(csv_file, mode="r", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    for row in reader:
        products.append(Product(row))
active_products = [product for product in products if product.active]
inactive_products = [product for product in products if not product.active]

print(f"Found {len(products)} products.")
print(f"Found {len(active_products)} active products.")
print('inactive Products are:')
for product in inactive_products:
    print(f'-- {product.name}')

# Step 2: Create PDF document
styles = getSampleStyleSheet()
# centered title style
centered_name_style = styles["Title"].clone('CenteredName')
centered_name_style.alignment = TA_CENTER
centered_name_style.fontSize = 20
centered_name_style.leading = 22
# Create a centered style for labels
centered_label_style = styles["Normal"].clone('CenteredLabel')
centered_label_style.alignment = TA_CENTER
centered_label_style.fontSize = 14  # bigger font size
centered_label_style.leading = 24   # line height
# Create a centered style for labels
centered_code_style = styles["Normal"].clone('CenteredLabel')
centered_code_style.alignment = TA_CENTER
centered_code_style.fontSize = 9  # bigger font size
centered_code_style.leading = 12   # line height
# supplier  style
supplier_style = styles["Title"].clone('CenteredName')
supplier_style.alignment = TA_CENTER
supplier_style.fontSize = 12
supplier_style.leading = 16


doc = SimpleDocTemplate(pdf_file, pagesize=A4)
frame = Frame()
story = []
products_to_print = active_products if only_add_if_active else products

for count, product in enumerate(products_to_print):
    content = product.get_content_for_pdf()

    # Put content into a single table cell
    frame_table = frame.fill_with_content(content)

    # make sure block is not separated by page break
    entry_block = KeepTogether(frame_table)

    # append block to pdf story, add some whitespace
    story.append(Spacer(1, 15))
    story.append(entry_block)

    if each_label_on_new_page:
        story.append(PageBreak())
    else:
        # if two labels are on one page, a space is added after every even box
        if count % 2 == 0:
            print(count)
            story.append(Spacer(1, 90))

    if count == 10 and print_only_first_ten:
        break


# Step 4: Build the PDF
doc.build(story)
print(f"PDF saved as: {os.path.join(os.getcwd(), pdf_file)}")
