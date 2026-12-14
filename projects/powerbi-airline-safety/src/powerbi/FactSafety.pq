let
    Source   = Csv.Document(File.Contents(CsvFolder & "FactSafety.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
        {"AirlineKey", Int64.Type}, {"PeriodKey", Int64.Type}, {"Incidents", Int64.Type},
        {"FatalAccidents", Int64.Type}, {"Fatalities", Int64.Type}, {"ExposureASK", Int64.Type}})
in
    Typed
