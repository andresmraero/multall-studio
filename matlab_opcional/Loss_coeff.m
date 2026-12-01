clc
clear
close all

%% ============================================================
% plot_entropy_loss_spanwise_rows.m
%
% Plotea la distribución spanwise del entropy loss coefficient
% en la salida de cada fila (stators y rotors).
%
% - Leyendas corregidas:
%     Stator 1 exit, Stator 2 exit, ...
%     Rotor 1 exit,  Rotor 2 exit,  ...
%
% - Los average values NO se muestran en los plots.
% - Los average values SÍ se imprimen en la consola para usarlos
%   después en una tabla del TFG.
%
% Requiere un .mat exportado desde:
%   multall_to_matlab_with_losses.py
%
% Variables esperadas en el .mat:
%   - entropy_loss_coeff   [IM x JM x KM]
%   - JTEE                 [NROWS x 1] o [1 x NROWS]
%   - NROWS
%   - JM
%   - KM
%   - r_jk                 [JM x KM]
%
% Si JTEE viene del exportador Python, normalmente estará en 0-based.
% En ese caso activa:
%   indicesAreZeroBased = true;
%
% ============================================================

%% =========================
% USER SETTINGS
% ==========================
matfile = 'multall_export.mat';

dJ = 1;                      % puntos aguas abajo del trailing edge
useNormalizedSpan = true;    % true -> span 0..1 ; false -> radio real
indicesAreZeroBased = true;  % true si JTEE viene del exportador Python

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

requiredVars = {'entropy_loss_coeff','JTEE','NROWS','JM','KM','r_jk'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

entropy_loss_coeff = double(S.entropy_loss_coeff);
JTEE  = double(S.JTEE(:));
NROWS = double(S.NROWS);
JM    = double(S.JM);
KM    = double(S.KM);
r_jk  = double(S.r_jk);

if indicesAreZeroBased
    JTEE = JTEE + 1;
end

% Comprobación rápida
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
% EXIT PLANES
% ==========================
Jexit = min(JTEE + dJ, JM);

%% =========================
% ARRAYS FOR AVERAGE VALUES
% ==========================
avgLossStator = [];
avgLossRotor  = [];

%% =========================
% FIGURE 1: ALL STATORS (rotated: span fraction on y-axis)
% ==========================
figure('Name','Entropy loss coefficient - Stator exits','Color','w');
hold on; grid on; box on;

legendEntriesStator = {};
statorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Stator"
        continue;
    end

    statorCount = statorCount + 1;

    j = Jexit(n);

    % Ya suele venir pitchwise-averaged, pero por robustez hacemos mean en I
    loss_span = squeeze(mean(entropy_loss_coeff(:, j, :), 1));
    loss_span = loss_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    % Plot rotated: x = loss, y = span
    plot(loss_span, yplot, style.statorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntriesStator{end+1} = sprintf('Stator %d exit', statorCount);

    % Average value (spanwise integrated average) -- integrate over physical span
    avgVal = trapz(yplot, loss_span) / (yplot(end) - yplot(1));
    avgLossStator(end+1) = avgVal;
end

xlabel('Entropy loss coefficient','Interpreter','latex','FontSize',style.labelFont);
if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
title('\textbf{Spanwise distribution of entropy loss coefficient at stator outlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntriesStator,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);

set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 2: ALL ROTORS (rotated: span fraction on y-axis)
% ==========================
figure('Name','Entropy loss coefficient - Rotor exits','Color','w');
hold on; grid on; box on;

legendEntriesRotor = {};
rotorCount = 0;

for n = 1:NROWS
    if rowType(n) ~= "Rotor"
        continue;
    end

    rotorCount = rotorCount + 1;

    j = Jexit(n);

    loss_span = squeeze(mean(entropy_loss_coeff(:, j, :), 1));
    loss_span = loss_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        yplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        yplot = rspan;
    end

    % Plot rotated: x = loss, y = span
    plot(loss_span, yplot, style.rotorMarker, ...
        'LineWidth', style.lineWidth, ...
        'MarkerSize', style.markerSize);

    legendEntriesRotor{end+1} = sprintf('Rotor %d exit', rotorCount);

    % Average value (spanwise integrated average)
    avgVal = trapz(yplot, loss_span) / (yplot(end) - yplot(1));
    avgLossRotor(end+1) = avgVal;
end

xlabel('Entropy loss coefficient','Interpreter','latex','FontSize',style.labelFont);
if useNormalizedSpan
    ylabel('Span fraction','Interpreter','latex','FontSize',style.labelFont);
else
    ylabel('Radius','Interpreter','latex','FontSize',style.labelFont);
end
title('\textbf{Spanwise distribution of entropy loss coefficient at rotor outlet}', ...
    'Interpreter','latex','FontSize',style.titleFont);

hLeg = legend(legendEntriesRotor,'Location','best');
set(hLeg,'Interpreter','latex','FontSize',style.legendFont);

set(gca,'FontSize',style.axisFont);

%% =========================
% FIGURE 3: SUBPLOTS, ONE PER ROW
% ==========================
nCols = 2;
nRowsPlot = ceil(NROWS / nCols);

figure('Name','Entropy loss coefficient - All row exits','Color','w');

statorCount = 0;
rotorCount  = 0;

for n = 1:NROWS
    subplot(nRowsPlot, nCols, n);
    hold on; grid on; box on;

    j = Jexit(n);

    loss_span = squeeze(mean(entropy_loss_coeff(:, j, :), 1));
    loss_span = loss_span(:);

    rspan = r_jk(j, :).';
    if useNormalizedSpan
        xplot = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));
    else
        xplot = rspan;
    end

    if rowType(n) == "Stator"
        statorCount = statorCount + 1;
        plot(xplot, loss_span, style.statorMarker, ...
            'LineWidth', style.lineWidth, ...
            'MarkerSize', style.markerSize);
        rowLabel = sprintf('Stator %d exit', statorCount);
    else
        rotorCount = rotorCount + 1;
        plot(xplot, loss_span, style.rotorMarker, ...
            'LineWidth', style.lineWidth, ...
            'MarkerSize', style.markerSize);
        rowLabel = sprintf('Rotor %d exit', rotorCount);
    end

    if useNormalizedSpan
        xlabel('Span fraction','Interpreter','latex','FontSize',style.subplotFont);
    else
        xlabel('Radius','Interpreter','latex','FontSize',style.subplotFont);
    end

    ylabel('\omega_s','Interpreter','latex','FontSize',style.subplotFont);
    title(rowLabel,'Interpreter','latex','FontSize',style.subplotFont);

    set(gca,'FontSize',style.subplotFont);
end

sgtitle('\textbf{Spanwise entropy loss coefficient at row exits}', ...
    'Interpreter','latex','FontSize',style.titleFont);

%% =========================
% PRINT AVERAGES TO CONSOLE
% ==========================
fprintf('\n============================================================\n');
fprintf('AVERAGE ENTROPY LOSS COEFFICIENT PER ROW\n');
fprintf('============================================================\n');

for i = 1:numel(avgLossStator)
    fprintf('Stator %d exit : %.6f\n', i, avgLossStator(i));
end

for i = 1:numel(avgLossRotor)
    fprintf('Rotor %d exit  : %.6f\n', i, avgLossRotor(i));
end

%% =========================
% OPTIONAL: CREATE MATLAB TABLE
% ==========================
rowName = {};
avgVal  = [];

for i = 1:numel(avgLossStator)
    rowName{end+1,1} = sprintf('Stator %d exit', i);
    avgVal(end+1,1) = avgLossStator(i);
end

for i = 1:numel(avgLossRotor)
    rowName{end+1,1} = sprintf('Rotor %d exit', i);
    avgVal(end+1,1) = avgLossRotor(i);
end

TavgLoss = table(rowName, avgVal, 'VariableNames', ...
    {'Row','AverageEntropyLossCoeff'});

fprintf('\n============================================================\n');
fprintf('MATLAB TABLE: AverageEntropyLossCoeff\n');
fprintf('============================================================\n');
disp(TavgLoss)

%% =========================
% OPTIONAL: SAVE TABLE TO CSV
% ==========================
saveAverageTableCSV = false;

if saveAverageTableCSV
    writetable(TavgLoss, 'average_entropy_loss_coeff_per_row.csv');
    fprintf('\n[OK] Saved: average_entropy_loss_coeff_per_row.csv\n');
end

%% =========================
% OPTIONAL: SAVE SPANWISE CURVES TO CSV
% ==========================
saveSpanwiseCurvesCSV = false;

if saveSpanwiseCurvesCSV
    outdir = 'entropy_loss_spanwise_exports';
    if ~exist(outdir,'dir')
        mkdir(outdir);
    end

    statorCount = 0;
    rotorCount  = 0;

    for n = 1:NROWS
        j = Jexit(n);
        loss_span = squeeze(mean(entropy_loss_coeff(:, j, :), 1));
        loss_span = loss_span(:);

        rspan = r_jk(j, :).';
        span  = (rspan - rspan(1)) ./ (rspan(end) - rspan(1));

        T = table((1:KM).', rspan, span, loss_span, ...
            'VariableNames', {'K','radius','span','entropy_loss_coeff'});

        if rowType(n) == "Stator"
            statorCount = statorCount + 1;
            fname = fullfile(outdir, sprintf('entropy_loss_stator_%02d_Jexit_%04d.csv', ...
                statorCount, j));
        else
            rotorCount = rotorCount + 1;
            fname = fullfile(outdir, sprintf('entropy_loss_rotor_%02d_Jexit_%04d.csv', ...
                rotorCount, j));
        end

        writetable(T, fname);
    end

    fprintf('\n[OK] Spanwise curve CSV files written to folder: %s\n', outdir);
end