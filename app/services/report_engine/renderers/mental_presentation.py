"""Ordinal display only. Categories and comparison labels are supplied by the engine."""
from reportlab.graphics.shapes import Drawing, Line, Circle, String
from reportlab.lib import colors
from reportlab.platypus import Paragraph, Spacer, KeepTogether
from xml.sax.saxutils import escape


def dimension_component(data, width, styles):
    categories = [key for key, _ in data['categories']]
    labels = dict(data['categories'])
    header = Paragraph(escape(data['heading']), styles['section'])
    description = Paragraph(escape('Categoria mais recente: ' + data['latest'] + '. Comparação oficial: ' + data['comparison'] + '.'), styles['body'])
    points = data['points']
    if not points:
        return [KeepTogether([header, description, Paragraph('Sem registros selecionados.', styles['metadata'])])]
    output = []
    for offset in range(0, len(points), 12):
        chunk = points[offset:offset+12]
        drawing = Drawing(width, 132)
        left, right, bottom, top = 84, width-15, 32, 120
        for pos, category in enumerate(categories):
            y=bottom+(top-bottom)*pos/4
            drawing.add(Line(left,y,right,y,strokeColor=colors.HexColor('#E2E8F0'),strokeWidth=.5))
            drawing.add(String(left-6,y-2,labels[category],textAnchor='end',fontName='Helvetica',fontSize=7))
        previous=None
        for i, point in enumerate(chunk):
            x=left+(right-left)*(i/(len(chunk)-1) if len(chunk)>1 else .5)
            # Categorical x positions distinguish coincident timestamps without inventing time.
            drawing.add(String(x,19,point['timestamp'][:5],textAnchor='middle',fontName='Helvetica',fontSize=7))
            drawing.add(String(x,7,'#'+str(point['id']),textAnchor='middle',fontName='Helvetica',fontSize=7))
            if point['answer'] not in categories:
                previous=None
                continue
            y=bottom+(top-bottom)*categories.index(point['answer'])/4
            if previous:drawing.add(Line(*previous,x,y,strokeColor=colors.HexColor('#356b9b'),strokeWidth=1.3))
            drawing.add(Circle(x,y,3,strokeColor=colors.HexColor('#356b9b'),fillColor=colors.white))
            previous=x,y
        output.append(KeepTogether([header, description, drawing] if offset == 0 else [header,drawing]))
        output.append(Spacer(1,6))
    return output
