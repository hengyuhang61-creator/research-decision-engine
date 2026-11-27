function receipt = render_lorenz_matlab(bundle, output)
% Render the verified RDE Lorenz observations as MATLAB-native graphics.
arguments
    bundle (1,1) string
    output (1,1) string
end
if isfolder(output)
    error("RDE:DestinationExists", "Choose a new MATLAB figure directory.");
end
d = jsondecode(fileread(fullfile(bundle, "document.json")));
if ~strcmp(d.family, "control") || numel(d.figure.series) ~= 1
    error("RDE:UnsupportedFigure", "Expected the Lorenz manuscript and one measured series.");
end
observed = readtable(fullfile(bundle, "results.csv"), TextType="string");
x = observed.(d.figure.x);
y = observed.(d.figure.series.key);
selected = observed.label == string(d.featured);
if nnz(selected) ~= 1 || any(~isfinite(x)) || any(~isfinite(y))
    error("RDE:InvalidObservations", "Measurements and featured row must be present.");
end
if (strcmp(d.figure.x_scale,"log") && any(x <= 0)) || ...
        (strcmp(d.figure.y_scale,"log") && any(y <= 0))
    error("RDE:InvalidScale", "Log axes need strictly positive measurements.");
end
mkdir(output);
figureHandle = figure(Visible="off", Color="white", Units="centimeters", ...
    Position=[1, 1, d.figure.width_mm / 10, d.figure.height_mm / 10]);
cleanup = onCleanup(@() close(figureHandle));
ax = axes(figureHandle, FontSize=d.figure.font_pt);
plot(ax, x, y, "-o", Color=[18,93,108]/255, LineWidth=d.figure.line_pt, Tag="observations");
hold(ax, "on");
plot(ax, x(selected), y(selected), "o", MarkerSize=7, ...
    MarkerEdgeColor=[188,75,30]/255, MarkerFaceColor=[188,75,30]/255, Tag="featured");
ax.XScale = d.figure.x_scale;
ax.YScale = d.figure.y_scale;
ax.FontSize = d.figure.font_pt;
if d.figure.named_x
    xticks(ax, x);
    xticklabels(ax, observed.label);
end
xlabel(ax, d.figure.x_label, Interpreter="none");
ylabel(ax, d.figure.y_label, Interpreter="none");
if d.figure.grid
    grid(ax, "on");
end
legend(ax, [string(d.figure.series.label), string(d.featured)], Location="best", Interpreter="none");
sizeCm = [d.figure.width_mm,d.figure.height_mm] / 10;
figureHandle.PaperUnits = "centimeters";
figureHandle.PaperPosition = [0,0,sizeCm];
figureHandle.PaperSize = sizeCm;
savefig(figureHandle, fullfile(output,"lorenz.fig"));
print(figureHandle, fullfile(output,"lorenz.pdf"), "-dpdf", "-vector");
print(figureHandle, fullfile(output,"lorenz.svg"), "-dsvg", "-vector");
reopened = openfig(fullfile(output,"lorenz.fig"), "new", "invisible");
reopenCleanup = onCleanup(@() close(reopened));
points = findobj(reopened, Tag="observations");
highlight = findobj(reopened, Tag="featured");
assert(isequal(points.XData(:), x) && isequal(points.YData(:), y));
assert(isequal(highlight.XData(:), x(selected)) && isequal(highlight.YData(:), y(selected)));
assert(points.LineWidth == d.figure.line_pt && points.Parent.FontSize == d.figure.font_pt);
assert(strcmp(points.Parent.XScale, d.figure.x_scale) && strcmp(points.Parent.YScale, d.figure.y_scale));
assert(strcmp(points.Parent.XLabel.String, d.figure.x_label) && strcmp(points.Parent.YLabel.String, d.figure.y_label));
receipt = struct("matlab",version, "x",x, "y",y, "series",d.figure.series.label, ...
    "native_reopened",true, "line_pt",points.LineWidth, "font_pt",points.Parent.FontSize, ...
    "width_mm",d.figure.width_mm, "height_mm",d.figure.height_mm, ...
    "x_label",d.figure.x_label, "y_label",d.figure.y_label, ...
    "x_scale",points.Parent.XScale, "y_scale",points.Parent.YScale);
fileID = fopen(fullfile(output,"readback.json"),"w","n","UTF-8");
if fileID < 0
    error("RDE:ReceiptWrite", "Could not open MATLAB read-back receipt.");
end
receiptCleanup = onCleanup(@() fclose(fileID));
fprintf(fileID,"%s\n",jsonencode(receipt,PrettyPrint=true));
clear receiptCleanup
end
