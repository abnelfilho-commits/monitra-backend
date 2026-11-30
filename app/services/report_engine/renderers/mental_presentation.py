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
            drawing.add(String(x,7,point['timestamp'][11:16],textAnchor='middle',fontName='Helvetica',fontSize=7))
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


def comparison_component(data, width, styles):
    from reportlab.platypus import Table, TableStyle
    p=lambda text: Paragraph(escape(text), styles['metadata'])
    rows=[[p(x) for x in ['Dimensão','Categoria inicial','Categoria final','Mudança observada','Tendência longitudinal oficial']]]
    rows.extend([[p(x) for x in row] for row in data['rows']])
    table=Table(rows,colWidths=[width*f for f in [.22,.16,.16,.20,.26]],repeatRows=1,hAlign='LEFT')
    commands=[('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EFF6FF')),
              ('LINEBELOW',(0,0),(-1,0),.5,colors.HexColor('#CBD5E1')),
              ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]
    for i,row in enumerate(data['rows'],1):
        color={'Mais favorável':'#EAF4F1','Menos favorável':'#FFF1DF','Sem mudança':'#F1F5F9'}.get(row[3],'#FFFFFF')
        commands.append(('BACKGROUND',(3,i),(3,i),colors.HexColor(color)))
    table.setStyle(TableStyle(commands))
    return [KeepTogether([Paragraph('Comparativo das sete dimensões',styles['section']),
            Paragraph('Extremos descritivos do período; não substituem a tendência oficial, que considera todos os registros. Lacunas não foram preenchidas.',styles['body']),table]),Spacer(1,8)]


def overview_component(data, width, styles):
    dimensions=data['dimensions'];points=dimensions[0]['points'] if dimensions else []
    if not points:return []
    palette=['#356B9B','#8765A5','#B2793D','#438C89','#64749A','#A56283','#79803F']
    output=[Paragraph('Visão consolidada das sete dimensões',styles['section']),
            Paragraph('Posições ordinais relativas, sem escore global. Linhas podem se sobrepor; os gráficos individuais detalham cada dimensão. Datas e horários em UTC.',styles['body'])]
    for offset in range(0,len(points),12):
        chunk=points[offset:offset+12];drawing=Drawing(width,150);left,right,bottom,top=88,width-15,35,133
        for pos,label in [(0,'Menos favorável'),(2,'Intermediário'),(4,'Mais favorável')]:
            y=bottom+(top-bottom)*pos/4
            drawing.add(Line(left,y,right,y,strokeColor=colors.HexColor('#E2E8F0'),strokeWidth=.5))
            drawing.add(String(left-6,y-2,label,textAnchor='end',fontName='Helvetica',fontSize=7))
        for i,point in enumerate(chunk):
            x=left+(right-left)*(i/(len(chunk)-1) if len(chunk)>1 else .5)
            drawing.add(String(x,20,point['timestamp'][:5],textAnchor='middle',fontName='Helvetica',fontSize=7))
            drawing.add(String(x,9,point['timestamp'][11:16],textAnchor='middle',fontName='Helvetica',fontSize=6))
        for j,dimension in enumerate(dimensions):
            categories=[v for v,_ in dimension['categories']];previous=None
            for i,point in enumerate(dimension['points'][offset:offset+12]):
                if point['answer'] not in categories:previous=None;continue
                x=left+(right-left)*(i/(len(chunk)-1) if len(chunk)>1 else .5)
                y=bottom+(top-bottom)*categories.index(point['answer'])/4
                if previous:drawing.add(Line(*previous,x,y,strokeColor=colors.HexColor(palette[j]),strokeWidth=1))
                drawing.add(Circle(x,y,2,strokeColor=colors.HexColor(palette[j]),fillColor=colors.white));previous=x,y
        output.extend([drawing,Spacer(1,5)])
    from reportlab.platypus import Table, TableStyle
    legend=[Paragraph('<font color="'+palette[j]+'">■</font> '+escape(dimension['heading']),styles['metadata']) for j,dimension in enumerate(dimensions)]
    legend += [''] * ((-len(legend)) % 3)
    table=Table([legend[i:i+3] for i in range(0,len(legend),3)],colWidths=[width/3]*3)
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP')]))
    output.extend([table,Spacer(1,8)])
    return [KeepTogether(output)] if len(points)<=12 else output
