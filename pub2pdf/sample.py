"""A small two-page document in the shape libmspub produces, for tests and the self-test.

XHTML matches pub2xhtml's output (librevenge SVG generator, including its bugs); RAW matches
pub2raw's dump of the same document.
"""

XHTML = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Strict//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-strict.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:svg="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
<body>
<?import namespace="svg" urn="http://www.w3.org/2000/svg"?>
<svg:svg version="1.1" xmlns:svg="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="8.2677in" height="11.6929in" viewBox="0 0 595.2756 841.8898" >
<svg:polygon points="36 36, 559 36, 559 108, 36 108, 36 36" style="fill: #002850; "/>
<svg:text x="38.88" y="108">
<svg:tspan font-family="Arial" font-weight="bold" font-size="0.3333" fill="#ffffff" >
Self-test heading</svg:tspan>
</svg:text>
<svg:defs>
  <svg:pattern id="img1" patternUnits="userSpaceOnUse" width="100" height="100">
<svg:image x="0" y="0" width="100" height="100" xlink:href="data:image/emf;base64,AQAAAGwAAAAAAAAAAAAAAP//////////AAAAAAAAAABnDAAAZwwAACBFTUYAAAEAgAAAAAIAAAABAAAAAAAAAAAAAAAAAAAAgAcAADgEAAClAgAAfQEAAAAAAAAAAAAAAAAAANVVCgBI0AUADgAAABQAAAAAAAAAEAAAABQAAAA=" />
  </svg:pattern>
</svg:defs>
<svg:polygon points="36 150, 236 150, 236 350, 36 350, 36 150" style="fill: url(#img1); "/>
<svg:text x="300" y="300">
<svg:tspan font-family="Arial" font-size="0.1667" fill="#000000" >
First paragraph</svg:tspan>
<svg:tspan font-family="Arial" font-size="0.1667" fill="#000000" >
Second paragraph</svg:tspan>
</svg:text>
</svg:svg>
<hr/>
<svg:svg version="1.1" xmlns:svg="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="8.2677in" height="11.6929in" viewBox="0 0 595.2756 841.8898" >
<svg:text x="300" y="400">
<svg:tspan font-family="Arial" font-size="0.25" fill="#000000" >
Page two</svg:tspan>
</svg:text>
</svg:svg>
<hr/>
</body>
</html>
"""

RAW = """startDocument()
  startPage(svg:height: 11.6929in, svg:width: 8.2677in)
    startTextObject (fo:padding-bottom: 0.0400in, fo:padding-left: 0.0400in, fo:padding-right: 0.0400in, fo:padding-top: 0.0400in, svg:height: 1.0000in, svg:width: 7.2639in, svg:x: 0.5000in, svg:y: 0.5000in, draw:textarea-vertical-align: middle)
      openParagraph (fo:text-align: center)
        openSpan(fo:color: #ffffff, fo:font-size: 24pt, fo:font-weight: bold, style:font-name: Arial)
          insertText (Self-test heading)
        closeSpan()
      closeParagraph()
    endTextObject()
    startTextObject (fo:padding-bottom: 0.0400in, fo:padding-left: 0.0400in, fo:padding-right: 0.0400in, fo:padding-top: 0.0400in, svg:height: 2.0000in, svg:width: 3.0000in, svg:x: 4.0000in, svg:y: 2.0000in)
      openParagraph (fo:text-align: left)
        openSpan(fo:font-size: 12pt, style:font-name: Arial)
          insertText (First paragraph)
        closeSpan()
      closeParagraph()
      openParagraph (fo:text-align: right)
        openSpan(fo:font-size: 12pt, style:font-name: Arial)
          insertText (Second paragraph)
        closeSpan()
      closeParagraph()
    endTextObject()
  endPage()
  startPage(svg:height: 11.6929in, svg:width: 8.2677in)
    startTextObject (fo:padding-bottom: 0.0400in, fo:padding-left: 0.0400in, fo:padding-right: 0.0400in, fo:padding-top: 0.0400in, svg:height: 1.0000in, svg:width: 4.0000in, svg:x: 2.0000in, svg:y: 5.0000in)
      openParagraph ()
        openSpan(fo:font-size: 18pt, style:font-name: Arial)
          insertText (Page two)
        closeSpan()
      closeParagraph()
    endTextObject()
  endPage()
endDocument()
"""
