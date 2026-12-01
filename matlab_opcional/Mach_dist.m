clc
clear
close all

%% ============================================================
% plot_mach_spanwise_rows.m
%
% Spanwise distributions of Mach number:
%   - Absolute Mach for stators
%   - Relative Mach for rotors
%   - At entry and exit of each row
%   - Evaluated at fixed I = 18 (middle of channel)
%
% Same plotting style as the previous scripts.
%
% Average values are printed in the MATLAB console, not shown in plots.
%
% Required variables in the .mat file:
%   - mach_rel
%   - mach_abs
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

requiredVars = {'mach_rel','mach_abs','JLEE','JTEE','NROWS','JM','KM','r_jk'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

mach_rel = double(S.mach_rel);
mach_abs = double(S.mach_abs);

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

if Iref < 1 || Iref > size(mach_rel,1)
    error('Iref=%d fuera de rango. Valores válidos: 1..%d', Iref, size(mach_rel,1));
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
% ARRAYS FOR AVERAGE VALUES
% ==========================
avgMachStatorEntry = [];
avgMachStatorExit  = [];
avgMachRotorEntry  = [];
avgMachRotorExit   = [];

%% =========================
% FIGURE 1: STATOR ENTRIES (ABSOLUTE MACH)
% (Inverted: span fraction on y-axis)
% ==========================
figure('Name','Absolute Mach - Stator inlet','Color','w');
hold on; grid on; box on;

legendEntries = {};
statorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Stator"
        continue;
    end

    statorCount = statorCount + 1;
    j = Jentry(n);

    mach_span = squeeze(mach_abs(Iref, j, :));
    mach_span = mach_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1)); % now y axis
    else
        yplot = rspan;
    end
    xplot = mach_span; % mach on x-axis

    plot(xplot, yplot, style.statorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Stator %d inlet', statorCount);

    avgVal = trapz(yplot, xplot) / (yplot(end) - yplot(1)); % average over span (x averaged across y)
    avgMachStatorEntry(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Absolute Mach number, $M$','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of Mach number at stator inlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);
view(gca, 2); % ensure 2D view

%% =========================
% FIGURE 2: STATOR EXITS (ABSOLUTE MACH)
% ==========================
figure('Name','Absolute Mach - Stator outlet','Color','w');
hold on; grid on; box on;

legendEntries = {};
statorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Stator"
        continue;
    end

    statorCount = statorCount + 1;
    j = Jexit(n);

    mach_span = squeeze(mach_abs(Iref, j, :));
    mach_span = mach_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1)); % span fraction on y-axis
    else
        yplot = rspan; % radius on y-axis
    end
    xplot = mach_span; % mach on x-axis

    plot(xplot, yplot, style.statorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Stator %d outlet', statorCount);

    avgVal = trapz(yplot, xplot) / (yplot(end) - yplot(1)); % average over span (x averaged across y)
    avgMachStatorExit(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Absolute Mach number, $M$','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of Mach number at stator outlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);
view(gca, 2); % ensure 2D view

%% =========================
% FIGURE 3: ROTOR ENTRIES (RELATIVE MACH)
% ==========================
figure('Name','Relative Mach - Rotor inlet','Color','w');
hold on; grid on; box on;

legendEntries = {};
rotorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Rotor"
        continue;
    end

    rotorCount = rotorCount + 1;
    j = Jentry(n);

    mach_span = squeeze(mach_rel(Iref, j, :));
    mach_span = mach_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1)); % span fraction on y-axis
    else
        yplot = rspan; % radius on y-axis
    end

    plot(mach_span, yplot, style.rotorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Rotor %d inlet', rotorCount);

    avgVal = trapz(yplot, mach_span) / (yplot(end) - yplot(1)); % average over span (x averaged across y)
    avgMachRotorEntry(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Relative Mach number, $M$','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of rel Mach number at rotor inlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);
view(gca, 2); % ensure 2D view

%% =========================
% FIGURE 4: ROTOR EXITS (RELATIVE MACH)
% ==========================
figure('Name','Relative Mach - Rotor outlet','Color','w');
hold on; grid on; box on;

legendEntries = {};
rotorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Rotor"
        continue;
    end

    rotorCount = rotorCount + 1;
    j = Jexit(n);

    mach_span = squeeze(mach_rel(Iref, j, :));
    mach_span = mach_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1)); % span fraction on y-axis
    else
        yplot = rspan; % radius on y-axis
    end
    xplot = mach_span; % mach on x-axis

    plot(xplot, yplot, style.rotorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntries{end+1} = sprintf('Rotor %d outlet', rotorCount);

    avgVal = trapz(yplot, xplot) / (yplot(end) - yplot(1));
    avgMachRotorExit(end+1) = avgVal;
end

if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
xlabel('Relative Mach number, $M$','Interpreter','latex','FontSize',style.labelFont);
title('\textbf{Spanwise distribution of rel Mach number at rotor outlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntries,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);
set(gca,'FontSize',style.axisFont);
view(gca, 2); % ensure 2D view

%% =========================
% FIGURE 5: OVERVIEW SUBPLOTS
% ==========================
makeOverview = true;

if makeOverview
    NROWS_local = numel(rowType);
    nCols = 2;
    nRowsPlot = ceil(NROWS_local / nCols);

    figure('Name','Mach number overview','Color','w');

    statorCount = 0;
    rotorCount  = 0;

    for n = 1:NROWS_local
        subplot(nRowsPlot, nCols, n);
        hold on; grid on; box on;

        if rowType(n) == "Stator"
            statorCount = statorCount + 1;
            rowLabel = sprintf('Stator %d', statorCount);
            markerStyle = style.statorMarker;
            machField = mach_abs;
            yLabelText = '$M_{\mathrm{abs}}$';
        else
            rotorCount = rotorCount + 1;
            rowLabel = sprintf('Rotor %d', rotorCount);
            markerStyle = style.rotorMarker;
            machField = mach_rel;
            yLabelText = '$M_{\mathrm{rel}}$';
        end

        % Entry
        j1 = Jentry(n);
        mach_entry = squeeze(machField(Iref, j1, :));
        mach_entry = mach_entry(:);

        rspan1 = r_jk(j1, :).';
        if useNormalizedSpan
            xplot1 = (rspan1 - rspan1(1)) ./ (rspan1(end) - rspan1(1));
        else
            xplot1 = rspan1;
        end

        % Exit
        j2 = Jexit(n);
        mach_exit = squeeze(machField(Iref, j2, :));
        mach_exit = mach_exit(:);

        rspan2 = r_jk(j2, :).';
        if useNormalizedSpan
            xplot2 = (rspan2 - rspan2(1)) ./ (rspan2(end) - rspan2(1));
        else
            xplot2 = rspan2;
        end

        plot(xplot1, mach_entry, markerStyle, ...
            'LineWidth', style.lineWidth, ...
            'MarkerSize', style.markerSize, ...
            'DisplayName', 'Entry');

        plot(xplot2, mach_exit, '--', ...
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

    sgtitle('\textbf{Spanwise Mach number distributions at row entries and outlet}', ...
        'Interpreter','latex','FontSize',style.titleFont);
end

%% =========================
% PRINT AVERAGES TO CONSOLE
% ==========================
fprintf('\n============================================================\n');
fprintf('AVERAGE MACH NUMBERS PER ROW\n');
fprintf('============================================================\n');

fprintf('\n--- STATORS (ABSOLUTE MACH) ---\n');
for i = 1:numel(avgMachStatorEntry)
    fprintf('Stator %d inlet : %.6f\n', i, avgMachStatorEntry(i));
end
for i = 1:numel(avgMachStatorExit)
    fprintf('Stator %d outlet  : %.6f\n', i, avgMachStatorExit(i));
end

fprintf('\n--- ROTORS (RELATIVE MACH) ---\n');
for i = 1:numel(avgMachRotorEntry)
    fprintf('Rotor %d inlet  : %.6f\n', i, avgMachRotorEntry(i));
end
for i = 1:numel(avgMachRotorExit)
    fprintf('Rotor %d outlet   : %.6f\n', i, avgMachRotorExit(i));
end

% %% =========================
% % OPTIONAL: CREATE MATLAB TABLE
% % ==========================
% rowName = {};
% avgVal  = [];
% 
% for i = 1:numel(avgMachStatorEntry)
%     rowName{end+1,1} = sprintf('Stator %d entry', i);
%     avgVal(end+1,1) = avgMachStatorEntry(i);
% end
% 
% for i = 1:numel(avgMachStatorExit)
%     rowName{end+1,1} = sprintf('Stator %d exit', i);
%     avgVal(end+1,1) = avgMachStatorExit(i);
% end
% 
% for i = 1:numel(avgMachRotorEntry)
%     rowName{end+1,1} = sprintf('Rotor %d entry', i);
%     avgVal(end+1,1) = avgMachRotorEntry(i);
% end
% 
% for i = 1:numel(avgMachRotorExit)
%     rowName{end+1,1} = sprintf('Rotor %d exit', i);
%     avgVal(end+1,1) = avgMachRotorExit(i);
% end
% 
% TavgMach = table(rowName, avgVal, 'VariableNames', ...
%     {'Row','AverageMach'});
% 
% fprintf('\n============================================================\n');
% fprintf('MATLAB TABLE: AverageMach\n');
% fprintf('============================================================\n');
% disp(TavgMach)
% 
% %% =========================
% % OPTIONAL: SAVE TABLE TO CSV
% % ==========================
% saveAverageTableCSV = false;
% 
% if saveAverageTableCSV
%     writetable(TavgMach, 'average_mach_per_row.csv');
%     fprintf('\n[OK] Saved: average_mach_per_row.csv\n');
% end