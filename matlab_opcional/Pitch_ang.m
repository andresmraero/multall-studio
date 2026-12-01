clc
clear
close all

%% ============================================================
% plot_pitchwise_angles_spanwise_rows.m
%
% Spanwise distributions of pitchwise flow angle:
%   - Absolute alpha for stators
%   - Relative beta for rotors
%   - At entry and exit of each row
%   - Evaluated at fixed I = 18 (middle of channel)
%
% Same plotting style as the previous scripts.
%
% Average values are printed in the MATLAB console, not shown in plots.
%
% Required variables in the .mat file:
%   - vx
%   - vr
%   - vt_rel
%   - vt_abs
%   - JLEE
%   - JTEE
%   - NROWS
%   - JM
%   - KM
%   - r_jk
%
% If JLEE/JTEE come from the Python exporter, they are usually 0-based.
% In that case set:
%   indicesAreZeroBased = true;
%
% ============================================================

%% =========================
% USER SETTINGS
% ==========================
matfile = 'multall_export.mat';

Iref = 18;                  % fixed pitchwise location
dJ_entry = 1;               % upstream offset from LE
dJ_exit  = 1;               % downstream offset from TE

useNormalizedSpan = true;   % true -> span 0..1 ; false -> radius
indicesAreZeroBased = true; % true if JLEE/JTEE came from Python exporter

% -------------------------
% COMMON STYLE
% -------------------------
style.lineWidth   = 1.8;
style.markerSize  = 6;

style.axisFont    = 20;
style.labelFont   = 24;
style.titleFont   = 26;
style.legendFont  = 18;
style.subplotFont = 15;

style.statorMarker = '-o';
style.rotorMarker  = '-s';

%% =========================
% LOAD DATA
% ==========================
S = load(matfile);

requiredVars = {'vx','vr','vt_rel','vt_abs','JLEE','JTEE','NROWS','JM','KM','r_jk'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

vx    = double(S.vx);
vr    = double(S.vr);
vtRel = double(S.vt_rel);
vtAbs = double(S.vt_abs);

JLEE  = double(S.JLEE(:));
JTEE  = double(S.JTEE(:));
NROWS = double(S.NROWS);
JM    = double(S.JM);
KM    = double(S.KM);
r_jk  = double(S.r_jk);

if indicesAreZeroBased
    JLEE = JLEE + 1;
    JTEE = JTEE + 1;
end

if Iref < 1 || Iref > size(vx,1)
    error('Iref=%d fuera de rango. Valores válidos: 1..%d', Iref, size(vx,1));
end

if mod(NROWS,2) ~= 0
    warning('NROWS=%d no es par. Revisa la identificación de filas.', NROWS);
end

%% =========================
% ROW TYPE CLASSIFICATION
% ==========================
rowType = strings(NROWS,1);
for n = 1:NROWS
    if mod(n,2)==1
        rowType(n) = "Stator";
    else
        rowType(n) = "Rotor";
    end
end

%% =========================
% ENTRY / EXIT PLANES
% ==========================
Jentry = max(JLEE - dJ_entry, 1);
Jexit  = min(JTEE + dJ_exit, JM);

%% =========================
% FLOW ANGLES
% ==========================
VMER = sqrt(vx.^2 + vr.^2);

% Relative pitchwise angle beta
beta_rel = atan2(vtRel, VMER) * 180/pi;

% Absolute pitchwise angle alpha
alpha_abs = atan2(vtAbs, VMER) * 180/pi;

%% =========================
% ARRAYS FOR AVERAGE VALUES
% ==========================
avgAlphaStatorEntry = [];
avgAlphaStatorExit  = [];
avgBetaRotorEntry   = [];
avgBetaRotorExit    = [];

%% =========================
% FIGURE 1: STATOR INLETS (ABSOLUTE ALPHA) - rotated (span on y)
% ==========================
figure('Name','Absolute pitchwise flow angle - Stator inlets','Color','w');
hold on; grid on; box on;

legendEntries = {};
statorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Stator"
        continue;
    end

    statorCount = statorCount + 1;
    j = Jentry(n);

    angle_span = squeeze(alpha_abs(Iref, j, :));
    angle_span = angle_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    % plot rotated: x is angle, y is span
    plot(angle_span, yplot, style.statorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Stator %d inlet', statorCount);

    avgVal = trapz(yplot, angle_span) / (yplot(end) - yplot(1));
    avgAlphaStatorEntry(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Absolute pitchwise flow angle, $\alpha$ [deg]','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of absolute pitchwise flow angle at stator inlets}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 2: STATOR OUTLETS (ABSOLUTE ALPHA) - rotated (span on y)
% ==========================
figure('Name','Absolute pitchwise flow angle - Stator outlets','Color','w');
hold on; grid on; box on;

legendEntries = {};
statorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Stator"
        continue;
    end

    statorCount = statorCount + 1;
    j = Jexit(n);

    angle_span = squeeze(alpha_abs(Iref, j, :));
    angle_span = angle_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    plot(angle_span, yplot, style.statorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Stator %d outlet', statorCount);

    avgVal = trapz(yplot, angle_span) / (yplot(end) - yplot(1));
    avgAlphaStatorExit(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Absolute pitchwise flow angle, $\alpha$ [deg]','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of absolute pitchwise flow angle at stator outlets}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 3: ROTOR INLETS (RELATIVE BETA) - rotated (span on y)
% ==========================
figure('Name','Relative pitchwise flow angle - Rotor inlets','Color','w');
hold on; grid on; box on;

legendEntries = {};
rotorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Rotor"
        continue;
    end

    rotorCount = rotorCount + 1;
    j = Jentry(n);

    angle_span = squeeze(beta_rel(Iref, j, :));
    angle_span = angle_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    plot(angle_span, yplot, style.rotorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Rotor %d inlet', rotorCount);

    avgVal = trapz(yplot, angle_span) / (yplot(end) - yplot(1));
    avgBetaRotorEntry(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Relative pitchwise flow angle, $\beta$ [deg]','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of relative pitchwise flow angle at rotor inlets}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 4: ROTOR OUTLETS (RELATIVE BETA) - rotated (span on y)
% ==========================
figure('Name','Relative pitchwise flow angle - Rotor outlets','Color','w');
hold on; grid on; box on;

legendEntries = {};
rotorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Rotor"
        continue;
    end

    rotorCount = rotorCount + 1;
    j = Jexit(n);

    angle_span = squeeze(beta_rel(Iref, j, :));
    angle_span = angle_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    plot(angle_span, yplot, style.rotorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Rotor %d outlet', rotorCount);

    avgVal = trapz(yplot, angle_span) / (yplot(end) - yplot(1));
    avgBetaRotorExit(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Relative pitchwise flow angle, $\beta$ [deg]','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of relative pitchwise flow angle at rotor outlets}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 5: OVERVIEW SUBPLOTS
% ==========================
makeOverview = true;

if makeOverview
    NROWS_local = numel(rowType);
    nCols = 2;
    nRowsPlot = ceil(NROWS_local / nCols);

    figure('Name','Pitchwise flow angle overview','Color','w');

    statorCount = 0;
    rotorCount  = 0;

    for n = 1:NROWS_local
        subplot(nRowsPlot, nCols, n);
        hold on; grid on; box on;

        if rowType(n) == "Stator"
            statorCount = statorCount + 1;
            rowLabel = sprintf('Stator %d', statorCount);
            markerStyle = style.statorMarker;
            angleField = alpha_abs;
            yLabelText = '$\alpha$ [deg]';
        else
            rotorCount = rotorCount + 1;
            rowLabel = sprintf('Rotor %d', rotorCount);
            markerStyle = style.rotorMarker;
            angleField = beta_rel;
            yLabelText = '$\beta$ [deg]';
        end

        % Entry
        j1 = Jentry(n);
        angle_entry = squeeze(angleField(Iref, j1, :));
        angle_entry = angle_entry(:);

        rspan1 = r_jk(j1, :).';
        if useNormalizedSpan
            xplot1 = (rspan1 - rspan1(1)) ./ (rspan1(end) - rspan1(1));
        else
            xplot1 = rspan1;
        end

        % Exit
        j2 = Jexit(n);
        angle_exit = squeeze(angleField(Iref, j2, :));
        angle_exit = angle_exit(:);

        rspan2 = r_jk(j2, :).';
        if useNormalizedSpan
            xplot2 = (rspan2 - rspan2(1)) ./ (rspan2(end) - rspan2(1));
        else
            xplot2 = rspan2;
        end

        plot(xplot1, angle_entry, markerStyle, ...
            'LineWidth', style.lineWidth, ...
            'MarkerSize', style.markerSize, ...
            'DisplayName', 'Entry');

        plot(xplot2, angle_exit, '--', ...
            'LineWidth', style.lineWidth, ...
            'DisplayName', 'Exit');

        if useNormalizedSpan
            xlabel('Span fraction','Interpreter','latex','FontSize',style.subplotFont);
        else
            xlabel('Radius','Interpreter','latex','FontSize',style.subplotFont);
        end

        ylabel(yLabelText,'Interpreter','latex','FontSize',style.subplotFont);
        title(rowLabel,'Interpreter','latex','FontSize',style.subplotFont);

        hLeg = legend('Location','best');
        set(hLeg,'Interpreter','latex');

        set(gca,'FontSize',style.subplotFont);
    end

    sgtitle('\textbf{Spanwise pitchwise flow angle distributions at row entries and exits}', ...
        'Interpreter','latex','FontSize',style.titleFont);
end

%% =========================
% PRINT AVERAGES TO CONSOLE
% ==========================
fprintf('\n============================================================\n');
fprintf('AVERAGE PITCHWISE FLOW ANGLES PER ROW\n');
fprintf('============================================================\n');

fprintf('\n--- STATORS (ABSOLUTE ALPHA) ---\n');
for i = 1:numel(avgAlphaStatorEntry)
    fprintf('Stator %d entry : %.6f deg\n', i, avgAlphaStatorEntry(i));
end
for i = 1:numel(avgAlphaStatorExit)
    fprintf('Stator %d exit  : %.6f deg\n', i, avgAlphaStatorExit(i));
end

fprintf('\n--- ROTORS (RELATIVE BETA) ---\n');
for i = 1:numel(avgBetaRotorEntry)
    fprintf('Rotor %d entry  : %.6f deg\n', i, avgBetaRotorEntry(i));
end
for i = 1:numel(avgBetaRotorExit)
    fprintf('Rotor %d exit   : %.6f deg\n', i, avgBetaRotorExit(i));
end

%% =========================
% OPTIONAL: CREATE MATLAB TABLE
% ==========================
rowName = {};
avgVal  = [];

for i = 1:numel(avgAlphaStatorEntry)
    rowName{end+1,1} = sprintf('Stator %d entry', i);
    avgVal(end+1,1) = avgAlphaStatorEntry(i);
end

for i = 1:numel(avgAlphaStatorExit)
    rowName{end+1,1} = sprintf('Stator %d exit', i);
    avgVal(end+1,1) = avgAlphaStatorExit(i);
end

for i = 1:numel(avgBetaRotorEntry)
    rowName{end+1,1} = sprintf('Rotor %d entry', i);
    avgVal(end+1,1) = avgBetaRotorEntry(i);
end

for i = 1:numel(avgBetaRotorExit)
    rowName{end+1,1} = sprintf('Rotor %d exit', i);
    avgVal(end+1,1) = avgBetaRotorExit(i);
end

TavgAngles = table(rowName, avgVal, 'VariableNames', ...
    {'Row','AveragePitchwiseFlowAngle_deg'});

fprintf('\n============================================================\n');
fprintf('MATLAB TABLE: AveragePitchwiseFlowAngle_deg\n');
fprintf('============================================================\n');
disp(TavgAngles)

%% =========================
% OPTIONAL: SAVE TABLE TO CSV
% ==========================
saveAverageTableCSV = false;

if saveAverageTableCSV
    writetable(TavgAngles, 'average_pitchwise_flow_angle_per_row.csv');
    fprintf('\n[OK] Saved: average_pitchwise_flow_angle_per_row.csv\n');
end