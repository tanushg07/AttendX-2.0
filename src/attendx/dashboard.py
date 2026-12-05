"""Web dashboard for monitoring attendance (Plotly / Dash)."""

import logging
from datetime import date, datetime, timedelta

import dash
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import plotly.graph_objs as go
from dash import Input, Output, State, dash_table, dcc, html

from attendx.database import AttendanceRepository

logger = logging.getLogger(__name__)


class AttendanceDashboard:
    """Attendance monitoring dashboard backed by an :class:`AttendanceRepository`."""

    def __init__(self, repository: AttendanceRepository, port: int = 8050):
        self.db = repository
        self.port = port

        # Initialize Dash app with Bootstrap theme
        self.app = dash.Dash(
            __name__,
            external_stylesheets=[dbc.themes.BOOTSTRAP, dbc.icons.FONT_AWESOME],
            suppress_callback_exceptions=True,
        )

        self.app.title = "Attendance Dashboard"

        # Setup layout
        self._setup_layout()

        # Setup callbacks
        self._setup_callbacks()

        logger.info("Dashboard initialized")

    def _setup_layout(self):
        """Setup dashboard layout."""
        self.app.layout = dbc.Container(
            [
                # Header
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H1(
                                    [
                                        html.I(className="fas fa-chart-line me-3"),
                                        "Attendance Monitoring Dashboard",
                                    ],
                                    className="text-primary mb-0",
                                ),
                                html.P(
                                    "Real-time attendance tracking & analytics",
                                    className="text-muted",
                                ),
                            ],
                            width=8,
                        ),
                        dbc.Col(
                            [
                                html.Div(
                                    [
                                        html.H4(id="current-time", className="text-end mb-0"),
                                        html.P(
                                            id="current-date", className="text-end text-muted mb-0"
                                        ),
                                    ]
                                )
                            ],
                            width=4,
                            className="text-end",
                        ),
                    ],
                    className="mb-4 mt-3",
                ),
                html.Hr(),
                # Quick Stats Cards
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                dbc.Card(
                                    [
                                        dbc.CardBody(
                                            [
                                                html.Div(
                                                    [
                                                        html.I(
                                                            className="fas fa-users fa-2x text-primary"
                                                        ),
                                                        html.H3(
                                                            id="total-present", className="mt-2"
                                                        ),
                                                        html.P(
                                                            "Present Today",
                                                            className="text-muted mb-0",
                                                        ),
                                                    ],
                                                    className="text-center",
                                                )
                                            ]
                                        )
                                    ],
                                    className="shadow-sm",
                                )
                            ],
                            width=3,
                        ),
                        dbc.Col(
                            [
                                dbc.Card(
                                    [
                                        dbc.CardBody(
                                            [
                                                html.Div(
                                                    [
                                                        html.I(
                                                            className="fas fa-user-check fa-2x text-success"
                                                        ),
                                                        html.H3(
                                                            id="total-persons", className="mt-2"
                                                        ),
                                                        html.P(
                                                            "Total Persons",
                                                            className="text-muted mb-0",
                                                        ),
                                                    ],
                                                    className="text-center",
                                                )
                                            ]
                                        )
                                    ],
                                    className="shadow-sm",
                                )
                            ],
                            width=3,
                        ),
                        dbc.Col(
                            [
                                dbc.Card(
                                    [
                                        dbc.CardBody(
                                            [
                                                html.Div(
                                                    [
                                                        html.I(
                                                            className="fas fa-percentage fa-2x text-info"
                                                        ),
                                                        html.H3(
                                                            id="avg-confidence", className="mt-2"
                                                        ),
                                                        html.P(
                                                            "Avg Confidence",
                                                            className="text-muted mb-0",
                                                        ),
                                                    ],
                                                    className="text-center",
                                                )
                                            ]
                                        )
                                    ],
                                    className="shadow-sm",
                                )
                            ],
                            width=3,
                        ),
                        dbc.Col(
                            [
                                dbc.Card(
                                    [
                                        dbc.CardBody(
                                            [
                                                html.Div(
                                                    [
                                                        html.I(
                                                            className="fas fa-clock fa-2x text-warning"
                                                        ),
                                                        html.H3(id="last-update", className="mt-2"),
                                                        html.P(
                                                            "Last Recognition",
                                                            className="text-muted mb-0",
                                                        ),
                                                    ],
                                                    className="text-center",
                                                )
                                            ]
                                        )
                                    ],
                                    className="shadow-sm",
                                )
                            ],
                            width=3,
                        ),
                    ],
                    className="mb-4",
                ),
                # Main Content Tabs
                dbc.Tabs(
                    [
                        # Live Feed Tab
                        dbc.Tab(
                            [
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-broadcast-tower me-2"
                                                                        ),
                                                                        "Live Recognition Feed",
                                                                    ]
                                                                )
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [html.Div(id="live-feed-container")]
                                                        ),
                                                    ],
                                                    className="shadow-sm",
                                                )
                                            ],
                                            width=12,
                                        )
                                    ],
                                    className="mt-3",
                                )
                            ],
                            label="Live Feed",
                            tab_id="live",
                        ),
                        # Analytics Tab
                        dbc.Tab(
                            [
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-chart-bar me-2"
                                                                        ),
                                                                        "Daily Attendance",
                                                                    ]
                                                                )
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [dcc.Graph(id="daily-attendance-chart")]
                                                        ),
                                                    ],
                                                    className="shadow-sm mb-3",
                                                )
                                            ],
                                            width=6,
                                        ),
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-chart-pie me-2"
                                                                        ),
                                                                        "Confidence Distribution",
                                                                    ]
                                                                )
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [
                                                                dcc.Graph(
                                                                    id="confidence-distribution"
                                                                )
                                                            ]
                                                        ),
                                                    ],
                                                    className="shadow-sm mb-3",
                                                )
                                            ],
                                            width=6,
                                        ),
                                    ],
                                    className="mt-3",
                                ),
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-chart-line me-2"
                                                                        ),
                                                                        "Hourly Recognition Timeline",
                                                                    ]
                                                                )
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [dcc.Graph(id="hourly-timeline")]
                                                        ),
                                                    ],
                                                    className="shadow-sm",
                                                )
                                            ],
                                            width=12,
                                        )
                                    ]
                                ),
                            ],
                            label="Analytics",
                            tab_id="analytics",
                        ),
                        # Reports Tab
                        dbc.Tab(
                            [
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-table me-2"
                                                                        ),
                                                                        "Attendance Records",
                                                                    ]
                                                                ),
                                                                dbc.ButtonGroup(
                                                                    [
                                                                        dbc.Button(
                                                                            [
                                                                                html.I(
                                                                                    className="fas fa-file-csv me-2"
                                                                                ),
                                                                                "Export CSV",
                                                                            ],
                                                                            id="export-csv-btn",
                                                                            color="success",
                                                                            size="sm",
                                                                        ),
                                                                        dbc.Button(
                                                                            [
                                                                                html.I(
                                                                                    className="fas fa-sync me-2"
                                                                                ),
                                                                                "Refresh",
                                                                            ],
                                                                            id="refresh-table-btn",
                                                                            color="primary",
                                                                            size="sm",
                                                                        ),
                                                                    ],
                                                                    className="float-end",
                                                                ),
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [
                                                                html.Div(
                                                                    [
                                                                        dbc.Row(
                                                                            [
                                                                                dbc.Col(
                                                                                    [
                                                                                        dbc.Label(
                                                                                            "Date:"
                                                                                        ),
                                                                                        dcc.DatePickerSingle(
                                                                                            id="date-picker",
                                                                                            date=date.today(),
                                                                                            display_format="YYYY-MM-DD",
                                                                                        ),
                                                                                    ],
                                                                                    width=4,
                                                                                ),
                                                                                dbc.Col(
                                                                                    [
                                                                                        dbc.Label(
                                                                                            "Filter by Person:"
                                                                                        ),
                                                                                        dcc.Dropdown(
                                                                                            id="person-filter",
                                                                                            placeholder="All persons",
                                                                                        ),
                                                                                    ],
                                                                                    width=4,
                                                                                ),
                                                                            ],
                                                                            className="mb-3",
                                                                        ),
                                                                    ]
                                                                ),
                                                                html.Div(id="attendance-table"),
                                                            ]
                                                        ),
                                                    ],
                                                    className="shadow-sm",
                                                )
                                            ],
                                            width=12,
                                        )
                                    ],
                                    className="mt-3",
                                )
                            ],
                            label="Reports",
                            tab_id="reports",
                        ),
                        # Person Analytics Tab
                        dbc.Tab(
                            [
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Card(
                                                    [
                                                        dbc.CardHeader(
                                                            [
                                                                html.H5(
                                                                    [
                                                                        html.I(
                                                                            className="fas fa-user-chart me-2"
                                                                        ),
                                                                        "Person Statistics",
                                                                    ]
                                                                )
                                                            ]
                                                        ),
                                                        dbc.CardBody(
                                                            [
                                                                dbc.Row(
                                                                    [
                                                                        dbc.Col(
                                                                            [
                                                                                dbc.Label(
                                                                                    "Select Person:"
                                                                                ),
                                                                                dcc.Dropdown(
                                                                                    id="person-select"
                                                                                ),
                                                                            ],
                                                                            width=6,
                                                                        )
                                                                    ],
                                                                    className="mb-3",
                                                                ),
                                                                html.Div(id="person-stats-content"),
                                                            ]
                                                        ),
                                                    ],
                                                    className="shadow-sm",
                                                )
                                            ],
                                            width=12,
                                        )
                                    ],
                                    className="mt-3",
                                )
                            ],
                            label="Person Analytics",
                            tab_id="person",
                        ),
                    ],
                    id="tabs",
                    active_tab="live",
                ),
                # Auto-refresh interval
                dcc.Interval(
                    id="interval-component",
                    interval=2 * 1000,  # 2 seconds for faster updates
                    n_intervals=0,
                ),
                # Download component
                dcc.Download(id="download-csv"),
            ],
            fluid=True,
            className="py-3",
        )

    def _setup_callbacks(self):
        """Setup all dashboard callbacks."""

        # Update current time
        @self.app.callback(
            [Output("current-time", "children"), Output("current-date", "children")],
            [Input("interval-component", "n_intervals")],
        )
        def update_time(n):
            now = datetime.now()
            return now.strftime("%H:%M:%S"), now.strftime("%A, %B %d, %Y")

        # Update quick stats
        @self.app.callback(
            [
                Output("total-present", "children"),
                Output("total-persons", "children"),
                Output("avg-confidence", "children"),
                Output("last-update", "children"),
            ],
            [Input("interval-component", "n_intervals")],
        )
        def update_stats(n):
            today = self.db.get_today_attendance()
            all_persons = self.db.get_all_persons()

            present_count = len(set([r["person_name"] for r in today]))
            total_persons = len(all_persons)

            avg_conf = 0
            if today:
                avg_conf = sum(r["confidence_score"] for r in today) / len(today)

            last_seen = "N/A"
            if today:
                last_seen = datetime.fromisoformat(today[0]["timestamp"]).strftime("%H:%M:%S")

            return (str(present_count), str(total_persons), f"{avg_conf:.1f}%", last_seen)

        # Update live feed
        @self.app.callback(
            Output("live-feed-container", "children"), [Input("interval-component", "n_intervals")]
        )
        def update_live_feed(n):
            records = self.db.get_today_attendance()[:50]  # Show last 50 records

            if not records:
                return dbc.Alert("No recognitions yet today", color="info")

            feed_items = []
            for record in records:
                confidence = record["confidence_score"]

                # Color coding based on confidence
                if confidence >= 80:
                    color = "success"
                    icon = "fa-check-circle"
                elif confidence >= 65:
                    color = "info"
                    icon = "fa-info-circle"
                elif confidence >= 50:
                    color = "warning"
                    icon = "fa-exclamation-triangle"
                else:
                    color = "danger"
                    icon = "fa-times-circle"

                feed_items.append(
                    dbc.ListGroupItem(
                        [
                            dbc.Row(
                                [
                                    dbc.Col(
                                        [
                                            html.I(className=f"fas {icon} fa-lg text-{color} me-3"),
                                            html.Strong(record["person_name"]),
                                        ],
                                        width=4,
                                    ),
                                    dbc.Col(
                                        [
                                            dbc.Badge(
                                                f"{confidence:.1f}%", color=color, className="me-2"
                                            ),
                                            dbc.Badge(record["source"], color="secondary"),
                                        ],
                                        width=4,
                                    ),
                                    dbc.Col(
                                        [html.Small(record["time"], className="text-muted")],
                                        width=4,
                                        className="text-end",
                                    ),
                                ]
                            )
                        ]
                    )
                )

            return dbc.ListGroup(feed_items)

        # Update daily attendance chart
        @self.app.callback(
            Output("daily-attendance-chart", "figure"), [Input("interval-component", "n_intervals")]
        )
        def update_daily_chart(n):
            # Get last 7 days
            records = []
            for i in range(7):
                target_date = (date.today() - timedelta(days=i)).isoformat()
                day_records = self.db.get_date_attendance(target_date)
                unique_persons = len(set([r["person_name"] for r in day_records]))
                records.append({"date": target_date, "count": unique_persons})

            df = pd.DataFrame(records)
            df = df.sort_values("date")

            fig = px.bar(
                df,
                x="date",
                y="count",
                title="Last 7 Days Attendance",
                labels={"count": "Unique Persons", "date": "Date"},
                color="count",
                color_continuous_scale="Blues",
            )

            fig.update_layout(xaxis_title="Date", yaxis_title="Persons Present", showlegend=False)

            return fig

        # Update confidence distribution
        @self.app.callback(
            Output("confidence-distribution", "figure"),
            [Input("interval-component", "n_intervals")],
        )
        def update_confidence_dist(n):
            today = self.db.get_today_attendance()

            if not today:
                return go.Figure().add_annotation(
                    text="No data available",
                    xref="paper",
                    yref="paper",
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                )

            confidences = [r["confidence_score"] for r in today]

            fig = go.Figure(
                data=[
                    go.Histogram(
                        x=confidences,
                        nbinsx=20,
                        marker_color="lightblue",
                        marker_line_color="darkblue",
                        marker_line_width=1,
                    )
                ]
            )

            fig.update_layout(
                title="Confidence Score Distribution",
                xaxis_title="Confidence %",
                yaxis_title="Frequency",
                showlegend=False,
            )

            return fig

        # Update hourly timeline
        @self.app.callback(
            Output("hourly-timeline", "figure"), [Input("interval-component", "n_intervals")]
        )
        def update_timeline(n):
            today = self.db.get_today_attendance()

            if not today:
                return go.Figure().add_annotation(
                    text="No data available",
                    xref="paper",
                    yref="paper",
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                )

            # Group by hour
            hourly_counts = {}
            for record in today:
                hour = record["time"][:2]
                hourly_counts[hour] = hourly_counts.get(hour, 0) + 1

            hours = sorted(hourly_counts.keys())
            counts = [hourly_counts[h] for h in hours]

            fig = go.Figure(
                data=[
                    go.Scatter(
                        x=hours,
                        y=counts,
                        mode="lines+markers",
                        line=dict(color="blue", width=2),
                        marker=dict(size=8),
                    )
                ]
            )

            fig.update_layout(
                title="Recognitions by Hour",
                xaxis_title="Hour",
                yaxis_title="Recognition Count",
                showlegend=False,
            )

            return fig

        # Update attendance table
        @self.app.callback(
            Output("attendance-table", "children"),
            [
                Input("interval-component", "n_intervals"),
                Input("date-picker", "date"),
                Input("person-filter", "value"),
                Input("refresh-table-btn", "n_clicks"),
            ],
        )
        def update_table(n, selected_date, person_filter, refresh_clicks):
            records = self.db.get_date_attendance(selected_date)

            if person_filter:
                records = [r for r in records if r["person_name"] == person_filter]

            if not records:
                return dbc.Alert("No records found", color="info")

            df = pd.DataFrame(records)

            return dash_table.DataTable(
                data=df.to_dict("records"),
                columns=[
                    {"name": "Person", "id": "person_name"},
                    {"name": "Time", "id": "time"},
                    {"name": "Confidence %", "id": "confidence_score"},
                    {"name": "Source", "id": "source"},
                    {"name": "Status", "id": "status"},
                ],
                style_table={"overflowX": "auto"},
                style_cell={"textAlign": "left", "padding": "10px"},
                style_header={"backgroundColor": "rgb(230, 230, 230)", "fontWeight": "bold"},
                style_data_conditional=[
                    {
                        "if": {"filter_query": "{confidence_score} >= 80"},
                        "backgroundColor": "rgb(220, 252, 220)",
                    },
                    {
                        "if": {"filter_query": "{confidence_score} < 60"},
                        "backgroundColor": "rgb(255, 220, 220)",
                    },
                ],
                page_size=20,
                sort_action="native",
                filter_action="native",
            )

        # Update person filter dropdown
        @self.app.callback(
            [Output("person-filter", "options"), Output("person-select", "options")],
            [Input("interval-component", "n_intervals")],
        )
        def update_person_dropdowns(n):
            persons = self.db.get_all_persons()
            options = [{"label": p["name"], "value": p["name"]} for p in persons]
            return options, options

        # Update person stats
        @self.app.callback(
            Output("person-stats-content", "children"), [Input("person-select", "value")]
        )
        def update_person_stats(person_name):
            if not person_name:
                return dbc.Alert("Select a person to view statistics", color="info")

            stats = self.db.get_person_stats(person_name)

            if not stats:
                return dbc.Alert(f"No data for {person_name}", color="warning")

            return dbc.Row(
                [
                    dbc.Col(
                        [
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                stats["total_recognitions"],
                                                className="text-primary",
                                            ),
                                            html.P(
                                                "Total Recognitions", className="text-muted mb-0"
                                            ),
                                        ]
                                    )
                                ]
                            )
                        ],
                        width=3,
                    ),
                    dbc.Col(
                        [
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                stats.get("unique_days", 0),
                                                className="text-success",
                                            ),
                                            html.P("Unique Days", className="text-muted mb-0"),
                                        ]
                                    )
                                ]
                            )
                        ],
                        width=3,
                    ),
                    dbc.Col(
                        [
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                f"{stats.get('avg_confidence', 0):.1f}%",
                                                className="text-info",
                                            ),
                                            html.P("Avg Confidence", className="text-muted mb-0"),
                                        ]
                                    )
                                ]
                            )
                        ],
                        width=3,
                    ),
                    dbc.Col(
                        [
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                stats["last_seen"][:10]
                                                if stats["last_seen"]
                                                else "N/A",
                                                className="text-warning",
                                            ),
                                            html.P("Last Seen", className="text-muted mb-0"),
                                        ]
                                    )
                                ]
                            )
                        ],
                        width=3,
                    ),
                ]
            )

        # Export CSV
        @self.app.callback(
            Output("download-csv", "data"),
            [Input("export-csv-btn", "n_clicks")],
            [State("date-picker", "date")],
            prevent_initial_call=True,
        )
        def export_csv(n_clicks, selected_date):
            if n_clicks:
                records = self.db.get_date_attendance(selected_date)
                df = pd.DataFrame(records)
                return dcc.send_data_frame(df.to_csv, f"attendance_{selected_date}.csv")

    def run(self, host: str = "127.0.0.1", debug: bool = False) -> None:
        """Start the dashboard server.

        The default host is loopback only. Binding to 0.0.0.0 exposes the
        dashboard to the whole network, and debug mode exposes an interactive
        debugger, so both must be enabled deliberately.
        """
        logger.info("Starting dashboard on http://%s:%d", host, self.port)
        self.app.run(debug=debug, port=self.port, host=host)
