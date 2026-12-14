// Power Query M: DimAirline. Set the CsvFolder parameter to the full path of data/processed/ (trailing slash).
let
    Source   = Csv.Document(File.Contents(CsvFolder & "DimAirline.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
        {"AirlineKey", Int64.Type}, {"Airline", type text},
        {"IncludesRegionalSubsidiaries", type logical}, {"AvailSeatKmPerWeek", Int64.Type}})
in
    Typed
