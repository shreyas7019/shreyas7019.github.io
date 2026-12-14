// Power Query M for the Energy & Emissions model.
// In Power BI Desktop: Transform data > New Source > Blank Query > Advanced Editor,
// paste each block below as its own query and name it exactly as the comment says.

// ---- Query: DataFolder (Parameter, Text) ----
// Set to the folder that holds data/processed, with a trailing backslash.
"C:\powerbi-energy-emissions\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]

// ---- Query: LoadCsv (Function; disable load) ----
(fileName as text, types as list) as table =>
let
    Source   = Csv.Document(File.Contents(DataFolder & fileName), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, types, "en-US")
in
    Typed

// ---- Query: DimCountry ----
let
    Source = LoadCsv("DimCountry.csv", {{"ISO3", type text}, {"Country", type text}, {"Region", type text}, {"SubRegion", type text}})
in
    Source

// ---- Query: DimYear ----
let
    Source = LoadCsv("DimYear.csv", {{"Year", Int64.Type}, {"Decade", type text}})
in
    Source

// ---- Query: DimEmissionSource ----
let
    Source = LoadCsv("DimEmissionSource.csv", {{"EmissionSource", type text}, {"SortOrder", Int64.Type}})
in
    Source

// ---- Query: DimEnergySource ----
let
    Source = LoadCsv("DimEnergySource.csv", {{"EnergySource", type text}, {"SourceGroup", type text}, {"SortOrder", Int64.Type}})
in
    Source

// ---- Query: FactEmissions ----
let
    Source = LoadCsv("FactEmissions.csv", {{"ISO3", type text}, {"Year", Int64.Type}, {"EmissionSource", type text}, {"CO2_Mt", type number}})
in
    Source

// ---- Query: FactEnergy ----
let
    Source = LoadCsv("FactEnergy.csv", {{"ISO3", type text}, {"Year", Int64.Type}, {"EnergySource", type text}, {"Consumption_TWh", type number}})
in
    Source

// ---- Query: FactPopulation ----
let
    Source = LoadCsv("FactPopulation.csv", {{"ISO3", type text}, {"Year", Int64.Type}, {"Population", type number}, {"GDP_USD", type number}})
in
    Source
