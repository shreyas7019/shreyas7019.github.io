let
    Source   = Csv.Document(File.Contents(CsvFolder & "DimPeriod.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
        {"PeriodKey", Int64.Type}, {"Period", type text},
        {"StartYear", Int64.Type}, {"EndYear", Int64.Type}, {"Years", Int64.Type}})
in
    Typed
