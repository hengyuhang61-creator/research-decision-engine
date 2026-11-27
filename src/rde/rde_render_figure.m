function rde_render_figure
% Render a prepared RDE handoff from the current folder.
request = jsondecode(fileread("matlab-request.json"));
if isfile("figure.fig") || isfile("native-readback.json")
    error("RDE:OutputExists", "Prepare a new MATLAB figure handoff.");
end
canvas = [request.width_mm, request.height_mm] / 10;
figureHandle = figure(Visible="off", Color="white", Units="centimeters", ...
    Position=[1, 1, canvas], PaperUnits="centimeters", PaperPosition=[0, 0, canvas], PaperSize=canvas);
cleanup = onCleanup(@() close(figureHandle));
layout = tiledlayout(figureHandle, ceil(numel(request.panels) / request.columns), ...
    request.columns, Padding="compact", TileSpacing="compact");
for index = 1:numel(request.panels)
    panel = request.panels(index);
    ax = nexttile(layout);
    ax.Tag = ["panel-" + string(panel.id)];
    ax.FontName = request.font;
    ax.FontSize = request.font_pt;
    hold(ax, "on");
    for item = 1:numel(panel.series)
        series = panel.series(item);
        rgb = hex2dec(reshape(char(series.color(2:end)), 2, 3).')' / 255;
        marker = string(series.marker);
        tag = "series-" + string(panel.id) + "-" + string(series.id);
        if strcmp(panel.kind, "line")
            plot(ax, series.x, series.y, Color=rgb, LineStyle=series.line_style, ...
                Marker=marker, MarkerSize=request.marker_pt, LineWidth=request.line_pt, ...
                DisplayName=series.label, Tag=tag);
        else
            scatter(ax, series.x, series.y, request.marker_pt ^ 2, rgb, marker, ...
                DisplayName=series.label, Tag=tag);
        end
    end
    ax.XScale = panel.axes.x.scale;
    ax.YScale = panel.axes.y.scale;
    xlabel(ax, panel.axes.x.label, Interpreter="none");
    ylabel(ax, panel.axes.y.label, Interpreter="none");
    applyAxis(ax, "x", panel.axes.x);
    applyAxis(ax, "y", panel.axes.y);
    if ~isempty(panel.title)
        title(ax, panel.title, Interpreter="none");
    end
    if panel.grid
        grid(ax, "on");
    end
    if panel.legend
        legend(ax, Location="best", Interpreter="none");
    end
end
savefig(figureHandle, "figure.fig");
print(figureHandle, "figure.pdf", "-dpdf", "-vector");
print(figureHandle, "figure.svg", "-dsvg", "-vector");
reopened = openfig("figure.fig", "new", "invisible");
closeReopened = onCleanup(@() close(reopened));
observedPanels = cell(numel(request.panels), 1);
for index = 1:numel(request.panels)
    panel = request.panels(index);
    ax = findobj(reopened, Tag="panel-" + string(panel.id));
    assert(isscalar(ax), "Expected exactly one native panel.");
    axesReadback = struct("x", readAxis(ax, "x"), "y", readAxis(ax, "y"));
    seriesReadback = cell(numel(panel.series), 1);
    for item = 1:numel(panel.series)
        series = panel.series(item);
        tag = "series-" + string(panel.id) + "-" + string(series.id);
        found = findobj(ax, Tag=tag);
        assert(isscalar(found), "Expected exactly one native series.");
        seriesReadback{item} = struct("id", series.id, "label", found.DisplayName, ...
            "x", found.XData(:), "y", found.YData(:));
    end
    observedPanels{index} = struct("id", panel.id, "axes", axesReadback, "series", {seriesReadback});
end
result = struct("matlab", version, "native_fig_reopened", true, "panels", {observedPanels});
stream = fopen("native-readback.json", "w", "n", "UTF-8");
assert(stream > 0, "Could not write native readback.");
closeReadback = onCleanup(@() fclose(stream));
fprintf(stream, "%s\n", jsonencode(result, PrettyPrint=true));
end

function applyAxis(ax, direction, model)
if direction == "x"
    if ~isempty(model.limits), xlim(ax, model.limits(:).'); end
    if ~isempty(model.ticks), xticks(ax, model.ticks(:).'); end
    ruler = ax.XAxis;
else
    if ~isempty(model.limits), ylim(ax, model.limits(:).'); end
    if ~isempty(model.ticks), yticks(ax, model.ticks(:).'); end
    ruler = ax.YAxis;
end
if model.scientific || model.digits > 0
    digits = model.digits;
    if digits == 0
        digits = 4;
    end
    if model.scientific
        labels = compose("%." + string(digits - 1) + "e", ruler.TickValues);
    else
        labels = compose("%." + string(digits) + "g", ruler.TickValues);
    end
    if direction == "x", xticklabels(ax, labels); else, yticklabels(ax, labels); end
end
end

function readback = readAxis(ax, direction)
if direction == "x"
    readback = struct("label", string(ax.XLabel.String), "scale", ax.XScale, ...
        "limits", ax.XLim, "ticks", ax.XTick, "tick_labels", {ax.XTickLabel}, ...
        "font", ax.FontName, "font_pt", ax.FontSize);
else
    readback = struct("label", string(ax.YLabel.String), "scale", ax.YScale, ...
        "limits", ax.YLim, "ticks", ax.YTick, "tick_labels", {ax.YTickLabel}, ...
        "font", ax.FontName, "font_pt", ax.FontSize);
end
end
