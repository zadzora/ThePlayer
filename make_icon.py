"""Render the SVG mark into a multi-resolution Windows icon from the build script."""
from struct import pack
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QSize
from PySide6.QtWidgets import QApplication
from art import icon


def build():
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    directory = bytearray(pack("<HHH", 0, 1, len(sizes)))
    images = bytearray()
    mark = icon("brand")
    for size in sizes:
        data = QByteArray()
        stream = QBuffer(data)
        stream.open(QIODevice.WriteOnly)
        if not mark.pixmap(QSize(size,size), 1.0).save(stream, "PNG"):
            raise RuntimeError("Could not render the application icon")
        stream.close()
        offset = 6 + 16 * len(sizes) + len(images)
        directory.extend(pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        images.extend(bytes(data))
    with open("app.ico", "wb") as file:
        file.write(directory + images)


if __name__ == "__main__":
    app = QApplication([])
    build()
