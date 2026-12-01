%% plot_velocity_triangles_midspan_no_labels.m
% Triángulos de velocidades sobre la stream surface a midspan
% sin etiquetas sobre los vectores y con leyenda por color/estilo.
%
% - Estatores: se dibuja el vector absoluto C
% - Rotores:   se dibujan C (absoluto), W (relativo) y U (velocidad periférica)
% - Entry / Exit se distinguen por estilo de línea
% - Se exporta la figura automáticamente a PNG y FIG

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';
Kmid = [];
indicesAreZeroBased = true;

dJ_entry = 1;
dJ_exit  = 1;

showBladeLines = true;
nExtraPitches = 0;
useMassWeightedAverage = false;

% escala geométrica de triángulos
triangleScaleFactor = 0.15;

% exportación
saveFigures = true;
outBaseName = 'velocity_triangles_midspan';
exportDPI = 300;

%% =========================
% ESTILO HOMOGÉNEO
% =========================
style.axisFont       = 18;
style.labelFont      = 22;
style.titleFont      = 24;
style.legendFont     = 16;
style.sgtitleFont    = 24;
style.subplotFont    = 14;

style.bladeColor     = [0 0 0];
style.bladeWidth     = 1.3;

style.statorColorC   = [0.00 0.35 0.85];   % azul
style.rotorColorC    = [0.85 0.20 0.10];   % rojo
style.rotorColorW    = [0.10 0.55 0.10];   % verde
style.rotorColorU    = [0.70 0.15 0.65];   % morado

style.entryLineStyle = '-';
style.exitLineStyle  = '-';
style.arrowWidth     = 1.8;
style.headSize       = 1;

%% =========================
% CARGA DE DATOS
% =========================
S = load(matfile);

requiredVars = {'vx','vr','vt_rel','vt_abs','theta_ijk','r_jk','sm_jk', ...
                'JLEE','JTEE','NROWS','pitch_j','IM','JM','KM'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

vx        = double(S.vx);
vr        = double(S.vr);
vt_abs    = double(S.vt_abs);
vt_rel    = double(S.vt_rel);
theta_ijk = double(S.theta_ijk);
r_jk      = double(S.r_jk);
sm_jk     = double(S.sm_jk);

JLEE  = double(S.JLEE(:));
JTEE  = double(S.JTEE(:));
NROWS = double(S.NROWS);
pitch_j = double(S.pitch_j(:));

IM = double(S.IM);
JM = double(S.JM);
KM = double(S.KM);

if indicesAreZeroBased
    JLEE = JLEE + 1;
    JTEE = JTEE + 1;
end

if isempty(Kmid)
    Kmid = round(KM/2);
end

%% =========================
% CLASIFICACIÓN DE FILAS
% =========================
rowType = strings(NROWS,1);
for n = 1:NROWS
    if mod(n,2)==1
        rowType(n) = "Stator";
    else
        rowType(n) = "Rotor";
    end
end

Jentry = max(JLEE - dJ_entry, 1);
Jexit  = min(JTEE + dJ_exit, JM);

%% =========================
% STREAM SURFACE A MIDSPAN
% =========================
sm_mid = sm_jk(:, Kmid);
r_mid  = r_jk(:, Kmid);
theta_midspan = squeeze(theta_ijk(:, :, Kmid));

theta_lower = theta_midspan(IM, :) - pitch_j(:).';
theta_upper = theta_midspan(1,  :) + pitch_j(:).';
thetaRef = 0.5 * ( max(theta_lower) + min(theta_upper) );

Xss = repmat(sm_mid(:).', IM, 1);
Yss = repmat(r_mid(:).', IM, 1) .* (theta_midspan - thetaRef);

xMinChan = min(Xss(:));
xMaxChan = max(Xss(:));

yMinPlot = inf;
yMaxPlot = -inf;
for m = -nExtraPitches:nExtraPitches
    dY = repmat((r_mid(:) .* pitch_j(:) * m).', IM, 1);
    Ytile = Yss + dY;
    yMinPlot = min(yMinPlot, min(Ytile(:)));
    yMaxPlot = max(yMaxPlot, max(Ytile(:)));
end

%% =========================
% PROMEDIOS EN CADA ESTACIÓN
% =========================
stations = struct('label',{},'family',{},'stationType',{}, ...
                  'rowIndex',{},'rowNumber',{},'J',{}, ...
                  'x0',{},'y0',{},'Vmer',{},'Ctheta',{},'Wtheta',{},'Utheta',{});

statorCount = 0;
rotorCount  = 0;
for n = 1:NROWS
    if rowType(n) == "Stator"
        statorCount = statorCount + 1;
        rowNum = statorCount;
    else
        rotorCount = rotorCount + 1;
        rowNum = rotorCount;
    end

    for stationFlag = 1:2
        if stationFlag == 1
            j = Jentry(n);
            stName = 'entry';
        else
            j = Jexit(n);
            stName = 'exit';
        end

        x0 = sm_mid(j);
        y0 = 0.0;

        [Vmer_bar, Ctheta_bar, Wtheta_bar] = averageVelocitiesAtStation( ...
            j, Kmid, vx, vr, vt_abs, vt_rel, theta_midspan, r_mid, thetaRef, useMassWeightedAverage);

        Utheta_bar = Ctheta_bar - Wtheta_bar;

        stations(end+1).label       = sprintf('%s %d %s', rowType(n), rowNum, stName);
        stations(end).family        = rowType(n);
        stations(end).stationType   = string(stName);
        stations(end).rowIndex      = n;
        stations(end).rowNumber     = rowNum;
        stations(end).J             = j;
        stations(end).x0            = x0;
        stations(end).y0            = y0;
        stations(end).Vmer          = Vmer_bar;
        stations(end).Ctheta        = Ctheta_bar;
        stations(end).Wtheta        = Wtheta_bar;
        stations(end).Utheta        = Utheta_bar;
    end
end

%% =========================
% ESCALA DE TRIÁNGULOS
% =========================
allComponents = [];
for k = 1:numel(stations)
    allComponents = [allComponents, ...
        abs(stations(k).Vmer), ...
        abs(stations(k).Ctheta), ...
        abs(stations(k).Wtheta), ...
        abs(stations(k).Utheta)];
end
velRef = max(allComponents);
xRange = xMaxChan - xMinChan;
vecScale = triangleScaleFactor * xRange / velRef;

%% =========================
% FIGURA 1: TRIÁNGULOS SOBRE STREAM SURFACE
% =========================
fig1 = figure('Name','Velocity triangles on midspan stream surface','Color','w');
hold on; grid on; box on;

if showBladeLines
    plotPlotallStyleBladeHalves( ...
        JLEE, JTEE, theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style);
end

for k = 1:numel(stations)
    st = stations(k);

    % estilo entry/exit
    if st.stationType == "entry"
        ls = style.entryLineStyle;
    else
        ls = style.exitLineStyle;
    end

    if st.family == "Stator"
        drawVectorArrow(st.x0, st.y0, ...
            vecScale*st.Vmer, vecScale*st.Ctheta, ...
            style.statorColorC, style.arrowWidth, style.headSize, ls);
    else
        drawVectorArrow(st.x0, st.y0, ...
            vecScale*st.Vmer, vecScale*st.Wtheta, ...
            style.rotorColorW, style.arrowWidth, style.headSize, ls);

        drawVectorArrow(st.x0, st.y0, ...
            vecScale*st.Vmer, vecScale*st.Ctheta, ...
            style.rotorColorC, style.arrowWidth, style.headSize, ls);

        xW = st.x0 + vecScale*st.Vmer;
        yW = st.y0 + vecScale*st.Wtheta;
        drawVectorArrow(xW, yW, ...
            0.0, vecScale*st.Utheta, ...
            style.rotorColorU, style.arrowWidth, style.headSize, ls);
    end
end

xlim([xMinChan xMaxChan]);
ylim([yMinPlot yMaxPlot]);

xlabel('Meridional coordinate $s_m$','Interpreter','latex','FontSize',style.labelFont);
ylabel('Pitchwise coordinate $r(\theta-\theta_{\mathrm{ref}})$','Interpreter','latex','FontSize',style.labelFont);
title(sprintf('\\textbf{Velocity triangles on stream surface at midspan ($K=%d$)}', Kmid), ...
    'Interpreter','latex','FontSize',style.titleFont);
set(gca,'FontSize',style.axisFont);

% Leyenda por color/estilo
h1 = plot(nan,nan, style.entryLineStyle, 'Color', style.statorColorC, 'LineWidth', style.arrowWidth);
h2 = plot(nan,nan, style.exitLineStyle,  'Color', style.statorColorC, 'LineWidth', style.arrowWidth);
h3 = plot(nan,nan, style.entryLineStyle, 'Color', style.rotorColorC,  'LineWidth', style.arrowWidth);
h4 = plot(nan,nan, style.exitLineStyle,  'Color', style.rotorColorC,  'LineWidth', style.arrowWidth);
h5 = plot(nan,nan, style.entryLineStyle, 'Color', style.rotorColorW,  'LineWidth', style.arrowWidth);
h6 = plot(nan,nan, style.exitLineStyle,  'Color', style.rotorColorW,  'LineWidth', style.arrowWidth);
h7 = plot(nan,nan, style.entryLineStyle, 'Color', style.rotorColorU,  'LineWidth', style.arrowWidth);
h8 = plot(nan,nan, style.exitLineStyle,  'Color', style.rotorColorU,  'LineWidth', style.arrowWidth);

legend([h1,h2,h3,h4,h5,h6,h7,h8], ...
    {'Stator $\mathbf{C}$ entry', ...
     'Stator $\mathbf{C}$ exit', ...
     'Rotor $\mathbf{C}$ entry', ...
     'Rotor $\mathbf{C}$ exit', ...
     'Rotor $\mathbf{W}$ entry', ...
     'Rotor $\mathbf{W}$ exit', ...
     'Rotor $\mathbf{U}$ entry', ...
     'Rotor $\mathbf{U}$ exit'}, ...
    'Interpreter','latex', 'FontSize',style.legendFont, 'Location','bestoutside');

%% ============================================================
% FUNCIONES LOCALES
% ============================================================

function [Vmer_bar, Ctheta_bar, Wtheta_bar] = averageVelocitiesAtStation( ...
    j, Kmid, vx, vr, vt_abs, vt_rel, theta_midspan, r_mid, thetaRef, useMassWeightedAverage)

    vx_line = squeeze(vx(:, j, Kmid));
    vr_line = squeeze(vr(:, j, Kmid));
    Cth_line = squeeze(vt_abs(:, j, Kmid));
    Wth_line = squeeze(vt_rel(:, j, Kmid));

    y_line = r_mid(j) * (theta_midspan(:, j) - thetaRef);

    [y_sorted, idx] = sort(y_line);
    vx_line  = vx_line(idx);
    vr_line  = vr_line(idx);
    Cth_line = Cth_line(idx);
    Wth_line = Wth_line(idx);

    Vmer_line = sqrt(vx_line.^2 + vr_line.^2);

    if useMassWeightedAverage
        w = Vmer_line;
        Vmer_bar   = trapz(y_sorted, Vmer_line .* w) / trapz(y_sorted, w);
        Ctheta_bar = trapz(y_sorted, Cth_line  .* w) / trapz(y_sorted, w);
        Wtheta_bar = trapz(y_sorted, Wth_line  .* w) / trapz(y_sorted, w);
    else
        denom = (y_sorted(end) - y_sorted(1));
        Vmer_bar   = trapz(y_sorted, Vmer_line) / denom;
        Ctheta_bar = trapz(y_sorted, Cth_line ) / denom;
        Wtheta_bar = trapz(y_sorted, Wth_line ) / denom;
    end
end


function drawVectorArrow(x0, y0, dx, dy, colorVec, lw, headSize, lineStyle)
% Dibuja un vector como quiver con control de estilo
    quiver(x0, y0, dx, dy, 0, ...
        'Color', colorVec, ...
        'LineWidth', lw, ...
        'MaxHeadSize', headSize, ...
        'LineStyle', lineStyle);
end


function plotPlotallStyleBladeHalves(JLEE, JTEE, theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style)
    for n = 1:numel(JLEE)
        jle = JLEE(n);
        jte = JTEE(n);

        if jle < 1 || jte > numel(sm_mid) || jle >= jte
            continue;
        end

        jr = jle:jte;
        xline = sm_mid(jr).';

        y_I1_center  = r_mid(jr).' .* (theta_midspan(1,  jr)  - thetaRef);
        y_IIM_center = r_mid(jr).' .* (theta_midspan(IM, jr) - thetaRef);

        y_IIM_lower  = r_mid(jr).' .* (theta_midspan(IM, jr) - pitch_j(jr).' - thetaRef);
        y_I1_upper   = r_mid(jr).' .* (theta_midspan(1,  jr) + pitch_j(jr).' - thetaRef);

        for m = -nExtraPitches:nExtraPitches
            shift = r_mid(jr).' .* pitch_j(jr).' * m;

            yl1 = y_IIM_lower + shift;
            yl2 = y_I1_center  + shift;
            plotClosedHalfBlade(xline, yl1, yl2, style.bladeColor, style.bladeWidth);

            yu1 = y_IIM_center + shift;
            yu2 = y_I1_upper   + shift;
            plotClosedHalfBlade(xline, yu1, yu2, style.bladeColor, style.bladeWidth);
        end
    end
end


function plotClosedHalfBlade(xline, yside1, yside2, lineColor, lineWidth)
    plot(xline, yside1, 'Color', lineColor, 'LineWidth', lineWidth);
    plot(xline, yside2, 'Color', lineColor, 'LineWidth', lineWidth);

    plot([xline(1), xline(1)], [yside1(1), yside2(1)], ...
        'Color', lineColor, 'LineWidth', lineWidth);

    plot([xline(end), xline(end)], [yside1(end), yside2(end)], ...
        'Color', lineColor, 'LineWidth', lineWidth);
end
