{
    "name": "Usta - Zapchastlar",
    "version": "16.0.1",
    "summary": "Zapchast katalogi, harakati va ustalar bo‘yicha qoldiq",
    "author": "Shohjahon Obruyev",
    "license": "LGPL-3",
    "depends": [
        "base",
        "call_center_employees",  
        "crm",                   
        "sales_team",             
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/zapchast_category_view.xml",
        "views/zapchast_view.xml",
        "views/menu_zapchast.xml",
    ],
    "installable": True,
    "application": True,
    "icon": "employee_zapchast/static/car-parts.png",
}
