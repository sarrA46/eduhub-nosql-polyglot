import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import dash
from dash import Dash, html, dcc, dash_table, Input, Output
import dash_bootstrap_components as dbc
import plotly.express as px

import analytics as an
import services as sv


app = Dash(
    __name__,
    external_stylesheets=[dbc.themes.LUX],
    suppress_callback_exceptions=True
)

app.title = "EduHub Analytics"


def card(title, value, color="primary"):
    return dbc.Card(
        dbc.CardBody([
            html.Small(title, className="text-muted"),
            html.H3(value, className=f"text-{color} mt-2")
        ]),
        className="shadow-sm border-0 rounded-4 h-100"
    )


def table(data):
    return dash_table.DataTable(
        data=data.to_dict("records"),
        columns=[{"name": c, "id": c} for c in data.columns],
        page_size=8,
        style_table={"overflowX": "auto"},
        style_cell={
            "padding": "12px",
            "textAlign": "left",
            "fontFamily": "Inter"
        },
        style_header={
            "backgroundColor": "#172033",
            "color": "white",
            "fontWeight": "bold"
        },
        style_data_conditional=[
            {
                "if": {"row_index": "odd"},
                "backgroundColor": "#F7F9FC"
            }
        ]
    )


sidebar = dbc.Col(
    [
        html.H2("◈ EduHub", className="text-white fw-bold mb-1"),
        html.Small(
            "Learning intelligence platform",
            className="text-secondary"
        ),
        html.Hr(className="border-secondary my-4"),

        html.P("ESPACE DE TRAVAIL", className="text-secondary small"),

        dbc.Nav(
            [
                dbc.NavLink("⌂  Vue générale", href="/", active="exact"),
                dbc.NavLink("◉  Engagement", href="/engagement"),
                dbc.NavLink("⚡  Temps réel", href="/realtime"),
                dbc.NavLink("⚙  Simulateur", href="/simulator"),
            ],
            vertical=True,
            pills=True,
        ),

        html.Div(
            [
                html.Hr(className="border-secondary"),
                html.Small("● Services opérationnels",
                           className="text-success")
            ],
            className="position-absolute bottom-0 mb-4"
        )
    ],
    width=2,
    className="bg-dark min-vh-100 p-4 position-relative"
)


def overview_page():
    k = an.kpis()
    monthly = an.monthly_enrollments()
    revenue = an.revenue_by_category()
    instructors = an.top_instructors()

    return dbc.Container(
        [
            html.H6("EDUHUB / ANALYTICS", className="text-primary mt-4"),
            html.H1("Vue générale", className="fw-bold"),
            html.P(
                "La performance de votre académie en un coup d’œil.",
                className="text-muted"
            ),

            dbc.Row(
                [
                    dbc.Col(card("Étudiants", f"{k['students']:,}"), md=2),
                    dbc.Col(card("Cours actifs", k["courses"]), md=2),
                    dbc.Col(card("Inscriptions", k["enrollments"]), md=2),
                    dbc.Col(card("Chiffre d'affaires", f"{k['revenue']:,.0f} €"), md=2),
                    dbc.Col(card("Complétion", f"{k['completion_rate']} %"), md=2),
                    dbc.Col(card("Note moyenne", f"{k['avg_rating']} / 5"), md=2),
                ],
                className="g-3 mb-4"
            ),

            dbc.Row(
                [
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.area(
                                    monthly,
                                    x="month",
                                    y="enrollments",
                                    title="Inscriptions mensuelles",
                                    color_discrete_sequence=["#316BFF"]
                                )
                            ),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=7
                    ),
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.bar(
                                    revenue,
                                    x="category",
                                    y="revenue",
                                    title="Revenus par catégorie",
                                    color="category"
                                )
                            ),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=5
                    )
                ],
                className="g-4"
            ),

            dbc.Row(
                [
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.bar(
                                    instructors,
                                    x="revenue",
                                    y="instructor",
                                    orientation="h",
                                    title="Formateurs leaders",
                                    color_discrete_sequence=["#18B9A0"]
                                )
                            ),
                            className="border-0 shadow-sm rounded-4 mt-4"
                        ),
                        md=6
                    ),
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.pie(
                                    an.status_funnel(),
                                    names="status",
                                    values="count",
                                    hole=.6,
                                    title="Statut des inscriptions"
                                )
                            ),
                            className="border-0 shadow-sm rounded-4 mt-4"
                        ),
                        md=6
                    )
                ]
            )
        ],
        fluid=True,
        className="p-4"
    )


def engagement_page():
    activity = an.platform_activity(90)
    grouped = activity.groupby("event_type", as_index=False)["total"].sum()

    return dbc.Container(
        [
            html.H6("EDUHUB / ENGAGEMENT", className="text-primary mt-4"),
            html.H1("Engagement apprenant", className="fw-bold"),
            html.P(
                "Analyse des comportements et de la progression.",
                className="text-muted"
            ),

            dbc.Row(
                [
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.area(
                                    activity,
                                    x="day",
                                    y="total",
                                    color="event_type",
                                    title="Activité de la plateforme"
                                )
                            ),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=8
                    ),
                    dbc.Col(
                        dbc.Card(
                            dcc.Graph(
                                figure=px.pie(
                                    grouped,
                                    names="event_type",
                                    values="total",
                                    hole=.6,
                                    title="Répartition des actions"
                                )
                            ),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=4
                    )
                ],
                className="g-4 mt-2"
            )
        ],
        fluid=True,
        className="p-4"
    )


def realtime_page():
    info = an.redis_info()
    dau = an.daily_active_users(30)

    return dbc.Container(
        [
            html.H6("EDUHUB / LIVE", className="text-primary mt-4"),
            html.H1("Temps réel", className="fw-bold"),
            html.P(
                "Surveillance instantanée de la plateforme.",
                className="text-muted"
            ),

            dbc.Row(
                [
                    dbc.Col(card("Clés Redis", info["keys"]), md=4),
                    dbc.Col(card("Mémoire utilisée", info["memory"]), md=4),
                    dbc.Col(
                        card(
                            "Visiteurs uniques",
                            int(dau.iloc[-1]["dau"])
                        ),
                        md=4
                    )
                ],
                className="g-3 mb-4"
            ),

            dbc.Row(
                [
                    dbc.Col(
                        dbc.Card(
                            html.Div([
                                html.H5("Classement global"),
                                table(an.top_students(10))
                            ], className="p-3"),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=6
                    ),
                    dbc.Col(
                        dbc.Card(
                            html.Div([
                                html.H5("Cours tendance"),
                                table(an.trending_courses(10))
                            ], className="p-3"),
                            className="border-0 shadow-sm rounded-4"
                        ),
                        md=6
                    )
                ],
                className="g-4"
            )
        ],
        fluid=True,
        className="p-4"
    )


def simulator_page():
    return dbc.Container(
        [
            html.H6("EDUHUB / SIMULATOR", className="text-primary mt-4"),
            html.H1("Simulateur d’activité", className="fw-bold"),
            html.P(
                "Injectez une action et observez son impact.",
                className="text-muted"
            ),

            dbc.Card(
                dbc.CardBody(
                    [
                        dbc.Row(
                            [
                                dbc.Col(
                                    [
                                        html.Label("Étudiant"),
                                        dbc.Input(
                                            id="user-id",
                                            type="number",
                                            value=100
                                        )
                                    ],
                                    md=3
                                ),
                                dbc.Col(
                                    [
                                        html.Label("Cours"),
                                        dbc.Input(
                                            id="course-id",
                                            type="number",
                                            value=1
                                        )
                                    ],
                                    md=3
                                ),
                                dbc.Col(
                                    [
                                        html.Label("Leçon"),
                                        dbc.Input(
                                            id="lesson-id",
                                            type="number",
                                            value=1
                                        )
                                    ],
                                    md=3
                                ),
                                dbc.Col(
                                    [
                                        html.Label("Action"),
                                        dcc.Dropdown(
                                            id="action",
                                            options=[
                                                {
                                                    "label": x,
                                                    "value": x
                                                }
                                                for x in [
                                                    "video_play",
                                                    "video_complete",
                                                    "quiz_submit",
                                                    "forum_post",
                                                    "resource_download"
                                                ]
                                            ],
                                            value="video_play"
                                        )
                                    ],
                                    md=3
                                )
                            ],
                            className="g-3"
                        ),

                        dbc.Button(
                            "▶ Envoyer l’événement",
                            id="send-event",
                            color="primary",
                            className="mt-4"
                        ),

                        html.Div(id="event-result", className="mt-3")
                    ]
                ),
                className="border-0 shadow-sm rounded-4"
            )
        ],
        fluid=True,
        className="p-4"
    )


app.layout = html.Div(
    [
        dcc.Location(id="url"),
        dbc.Row(
            [
                sidebar,
                dbc.Col(html.Div(id="page-content"), width=10)
            ],
            className="g-0"
        )
    ]
)


@app.callback(
    Output("page-content", "children"),
    Input("url", "pathname")
)
def display_page(pathname):
    if pathname == "/engagement":
        return engagement_page()
    if pathname == "/realtime":
        return realtime_page()
    if pathname == "/simulator":
        return simulator_page()
    return overview_page()


@app.callback(
    Output("event-result", "children"),
    Input("send-event", "n_clicks"),
    Input("user-id", "value"),
    Input("course-id", "value"),
    Input("lesson-id", "value"),
    Input("action", "value"),
    prevent_initial_call=True
)
def send_event(n_clicks, user_id, course_id, lesson_id, action):
    if not n_clicks:
        return ""

    if not sv.check_rate_limit(int(user_id)):
        return dbc.Alert(
            "Limite de débit atteinte.",
            color="warning"
        )

    result = sv.log_event(
        int(user_id),
        int(course_id),
        int(lesson_id),
        action,
        duration_sec=120
    )

    return dbc.Alert(
        f"Événement enregistré : {result}",
        color="success"
    )


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)