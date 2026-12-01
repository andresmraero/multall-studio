%% plot_mach_contours_midspan_streamsurface_plotallstyle_fixed.m
% Contours de Mach relativo y absoluto en la stream surface a midspan
% reproduciendo la lógica de PLOTALL para ANS='S' (un solo canal).
%
% Características:
%   - contourf independiente por cada pitch repetida
%   - medias palas dibujadas como en PLOTALL
%   - formato homogéneo con el resto de scripts
%   - resaltado selectivo:
%       * Mach relativo  -> resalta rotores
%       * Mach absoluto  -> resalta estátores
%
% Requiere:
%   - mach_rel, mach_abs, theta_ijk, r_jk, sm_jk, IM, JM, KM
%   - JLEE, JTEE, NROWS, pitch_j

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';   % <-- cambia si quieres
Kmid = [];                          % [] = usar midspan automático
nLevels = 80;                       % número de niveles de contour
showBladeLines = true;              % dibujar contornos de álabes
nExtraPitches = 1;                  % 0 = solo canal central; 1 = ±1 pitch extra
colormapName = 'turbo';             % 'parula', 'jet', 'turbo', etc.

indicesAreZeroBased = true;         % si JLEE/JTEE vienen del exportador Python

%% =========================
% ESTILO HOMOGÉNEO
% =========================
style.axisFont       = 18;
style.labelFont      = 22;
style.titleFont      = 24;
style.colorbarFont   = 16;
style.sgtitleFont    = 24;

style.activeColor    = [0 0 0];         % negro para la familia resaltada
style.inactiveColor  = [0.45 0.45 0.45];% gris para la familia no resaltada

style.activeLineWidth   = 1.8;
style.inactiveLineWidth = 0.9;

%% =========================
% CARGA DE DATOS
% =========================
S = load(matfile);

requiredVars = {'mach_rel','mach_abs','theta_ijk','r_jk','sm_jk','IM','JM','KM'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

mach_rel  = double(S.mach_rel);
mach_abs  = double(S.mach_abs);
theta_ijk = double(S.theta_ijk);
r_jk      = double(S.r_jk);
sm_jk     = double(S.sm_jk);

IM = double(S.IM);
JM = double(S.JM);
KM = double(S.KM);

if isempty(Kmid)
    Kmid = round(KM/2);
end

if Kmid < 1 || Kmid > KM
    error('Kmid=%d fuera de rango. KM=%d', Kmid, KM);
end

hasRows  = isfield(S,'JLEE') && isfield(S,'JTEE') && isfield(S,'NROWS');
hasPitch = isfield(S,'pitch_j');

if hasRows
    JLEE = double(S.JLEE(:));
    JTEE = double(S.JTEE(:));
    if indicesAreZeroBased
        JLEE = JLEE + 1;
        JTEE = JTEE + 1;
    end
    NROWS = double(S.NROWS);
else
    error('Faltan JLEE/JTEE/NROWS en el .mat');
end

if hasPitch
    pitch_j = double(S.pitch_j(:));
else
    error('Falta pitch_j en el .mat');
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

%% =========================
% STREAM SURFACE A MIDSPAN
% =========================
sm_mid = sm_jk(:, Kmid);                          % [JM x 1]
r_mid  = r_jk(:, Kmid);                          % [JM x 1]
theta_midspan = squeeze(theta_ijk(:, :, Kmid));  % [IM x JM]

% Referencia escalar tipo TMID (como en PLOTALL)
theta_lower = theta_midspan(IM, :) - pitch_j(:).';
theta_upper = theta_midspan(1,  :) + pitch_j(:).';
thetaRef = 0.5 * ( max(theta_lower) + min(theta_upper) );

% Coordenadas del canal central
Xss = repmat(sm_mid(:).', IM, 1);                      % [IM x JM]
Yss = repmat(r_mid(:).', IM, 1) .* (theta_midspan - thetaRef);

Mrel = squeeze(mach_rel(:, :, Kmid));                  % [IM x JM]
Mabs = squeeze(mach_abs(:, :, Kmid));                  % [IM x JM]

% Límites axiales del canal
xMinChan = min(Xss(:));
xMaxChan = max(Xss(:));

% Límites verticales para mostrar todas las pitches repetidas
yMinPlot = inf;
yMaxPlot = -inf;
for m = -nExtraPitches:nExtraPitches
    dY = repmat((r_mid(:) .* pitch_j(:) * m).', IM, 1);
    Ytile = Yss + dY;
    yMinPlot = min(yMinPlot, min(Ytile(:)));
    yMaxPlot = max(yMaxPlot, max(Ytile(:)));
end

%% =========================
% FIGURA 1: MACH RELATIVO (resaltar rotores)
% =========================
figure('Name','Mach number contour on midspan stream surface','Color','w');
hold on; grid on; box on;

plotPitchContours(Xss, Yss, Mrel, r_mid, pitch_j, nExtraPitches, nLevels);

cb = colorbar;
colormap(colormapName);
cb.TickLabelInterpreter = 'latex';
cb.FontSize = style.colorbarFont;

if showBladeLines
    plotPlotallStyleBladeHalves( ...
        JLEE, JTEE, rowType, "Rotor", ...
        theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style);
end

xlim([xMinChan xMaxChan]);
ylim([yMinPlot yMaxPlot]);

xlabel('Meridional coordinate','Interpreter','latex','FontSize',style.labelFont);
ylabel('Pitchwise coordinate','Interpreter','latex','FontSize',style.labelFont);
title(sprintf('\\textbf{Mach number on stream surface at midspan}'), ...
    'Interpreter','latex','FontSize',style.titleFont);
set(gca,'FontSize',style.axisFont);

% %% =========================
% % FIGURA 2: MACH ABSOLUTO (resaltar estátores)
% % =========================
% figure('Name','Absolute Mach contour on midspan stream surface','Color','w');
% hold on; grid on; box on;
% 
% plotPitchContours(Xss, Yss, Mabs, r_mid, pitch_j, nExtraPitches, nLevels);
% 
% cb = colorbar;
% colormap(colormapName);
% cb.TickLabelInterpreter = 'latex';
% cb.FontSize = style.colorbarFont;
% 
% if showBladeLines
%     plotPlotallStyleBladeHalves( ...
%         JLEE, JTEE, rowType, "Stator", ...
%         theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style);
% end
% 
% xlim([xMinChan xMaxChan]);
% ylim([yMinPlot yMaxPlot]);
% 
% xlabel('Meridional coordinate','Interpreter','latex','FontSize',style.labelFont);
% ylabel('Pitchwise coordinate','Interpreter','latex','FontSize',style.labelFont);
% title(sprintf('\\textbf{Absolute Mach number on stream surface at midspan}'),  ...
%     'Interpreter','latex','FontSize',style.titleFont);
% set(gca,'FontSize',style.axisFont);

% %% =========================
% % FIGURA 3: COMPARATIVA
% % =========================
% figure('Name','Mach contours comparison - midspan stream surface','Color','w');
% 
% subplot(1,2,1);
% hold on; grid on; box on;
% plotPitchContours(Xss, Yss, Mrel, r_mid, pitch_j, nExtraPitches, nLevels);
% cb1 = colorbar;
% cb1.TickLabelInterpreter = 'latex';
% cb1.FontSize = style.colorbarFont;
% colormap(colormapName);
% 
% if showBladeLines
%     plotPlotallStyleBladeHalves( ...
%         JLEE, JTEE, rowType, "Rotor", ...
%         theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style);
% end
% 
% xlim([xMinChan xMaxChan]);
% ylim([yMinPlot yMaxPlot]);
% xlabel('$s_m$','Interpreter','latex','FontSize',style.labelFont);
% ylabel('$r(\theta-\theta_{\mathrm{ref}})$','Interpreter','latex','FontSize',style.labelFont);
% title('\textbf{Relative Mach}','Interpreter','latex','FontSize',style.titleFont);
% set(gca,'FontSize',style.axisFont);
% 
% subplot(1,2,2);
% hold on; grid on; box on;
% plotPitchContours(Xss, Yss, Mabs, r_mid, pitch_j, nExtraPitches, nLevels);
% cb2 = colorbar;
% cb2.TickLabelInterpreter = 'latex';
% cb2.FontSize = style.colorbarFont;
% colormap(colormapName);
% 
% if showBladeLines
%     plotPlotallStyleBladeHalves( ...
%         JLEE, JTEE, rowType, "Stator", ...
%         theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style);
% end
% 
% xlim([xMinChan xMaxChan]);
% ylim([yMinPlot yMaxPlot]);
% xlabel('$s_m$','Interpreter','latex','FontSize',style.labelFont);
% ylabel('$r(\theta-\theta_{\mathrm{ref}})$','Interpreter','latex','FontSize',style.labelFont);
% title('\textbf{Absolute Mach}','Interpreter','latex','FontSize',style.titleFont);
% set(gca,'FontSize',style.axisFont);
% 
% sgtitle(sprintf('\\textbf{Midspan stream-surface Mach contours}'), ...
%     'Interpreter','latex','FontSize',style.sgtitleFont);

%% ============================================================
% FUNCIONES LOCALES
% ============================================================

function plotPitchContours(X, Y, Z, r_mid, pitch_j, nExtraPitches, nLevels)
% Dibuja contourf por cada pitch repetida, sin construir una malla gigante.
% Esto evita que se rellenen regiones sólidas del álabe por continuidad falsa.

    zmin = min(Z(:));
    zmax = max(Z(:));
    levels = linspace(zmin, zmax, nLevels);

    [IMloc, ~] = size(X);

    for m = -nExtraPitches:nExtraPitches
        dY = repmat((r_mid(:) .* pitch_j(:) * m).', IMloc, 1);
        Ytile = Y + dY;
        contourf(X, Ytile, Z, levels, 'LineColor', 'none');
    end
end


function plotPlotallStyleBladeHalves(JLEE, JTEE, rowType, activeFamily, ...
    theta_midspan, thetaRef, r_mid, sm_mid, IM, pitch_j, nExtraPitches, style)
% Reproduce la lógica de PLOTALL/SUB7 para ANS='S':
%
% Lower split blade:
%   - lado I=IM desplazado con -pitch
%   - lado I=1 sin desplazar
%
% Upper split blade:
%   - lado I=IM sin desplazar
%   - lado I=1 desplazado con +pitch
%
% Además:
%   - resalta solo la familia indicada en activeFamily
%   - la otra familia queda en gris y más fina

    for n = 1:numel(JLEE)
        jle = JLEE(n);
        jte = JTEE(n);

        if jle < 1 || jte > numel(sm_mid) || jle >= jte
            continue;
        end

        jr = jle:jte;
        xline = sm_mid(jr).';

        % lados del perfil dentro del canal
        y_I1_center  = r_mid(jr).' .* (theta_midspan(1,  jr)  - thetaRef);
        y_IIM_center = r_mid(jr).' .* (theta_midspan(IM, jr) - thetaRef);

        % vecinos periódicos
        y_IIM_lower  = r_mid(jr).' .* (theta_midspan(IM, jr) - pitch_j(jr).' - thetaRef);
        y_I1_upper   = r_mid(jr).' .* (theta_midspan(1,  jr) + pitch_j(jr).' - thetaRef);

        if rowType(n) == activeFamily
            thisColor = style.activeColor;
            thisWidth = style.activeLineWidth;
        else
            thisColor = style.inactiveColor;
            thisWidth = style.inactiveLineWidth;
        end

        for m = -nExtraPitches:nExtraPitches
            shift = r_mid(jr).' .* pitch_j(jr).' * m;

            % media pala inferior
            yl1 = y_IIM_lower + shift;
            yl2 = y_I1_center  + shift;
            plotClosedHalfBlade(xline, yl1, yl2, thisColor, thisWidth);

            % media pala superior
            yu1 = y_IIM_center + shift;
            yu2 = y_I1_upper   + shift;
            plotClosedHalfBlade(xline, yu1, yu2, thisColor, thisWidth);
        end
    end
end


function plotClosedHalfBlade(xline, yside1, yside2, lineColor, lineWidth)
% Dibuja una media pala cerrada con dos lados y uniones en LE y TE.

    plot(xline, yside1, 'Color', lineColor, 'LineWidth', lineWidth);
    plot(xline, yside2, 'Color', lineColor, 'LineWidth', lineWidth);

    % LE
    plot([xline(1), xline(1)], [yside1(1), yside2(1)], ...
        'Color', lineColor, 'LineWidth', lineWidth);

    % TE
    plot([xline(end), xline(end)], [yside1(end), yside2(end)], ...
        'Color', lineColor, 'LineWidth', lineWidth);
end
