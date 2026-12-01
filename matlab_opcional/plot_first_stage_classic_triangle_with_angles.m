%% plot_first_stage_classic_triangle_with_angles.m
% Diagrama clásico de triángulos de velocidades de la PRIMERA ETAPA
% con la disposición tipo figura de manual y mostrando ángulos de flujo:
%   - línea superior: diferencia de remolino Δc_theta
%   - línea inferior: U = r*Omega
%   - diagonales: c2 y w3
%   - lados:      w2 y c1
%   - ángulos:    alpha2, beta2, alpha1, beta3
%
% Se usa:
%   - c2  = velocidad absoluta a la salida del primer estátor / entrada rotor 1
%   - c1  = velocidad absoluta a la salida del primer rotor
%   - w2  = velocidad relativa a la entrada del primer rotor
%   - w3  = velocidad relativa a la salida del primer rotor
%
% Convención geométrica del diagrama (igual que el croquis clásico):
%   x -> componente tangencial
%   y -> componente meridional positiva hacia abajo
%
% Los ángulos alpha y beta se calculan respecto a la dirección meridional
% (vertical del diagrama), como es habitual en turbomáquinas.
%
% ------------------------------------------------------------

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';
Kmid = [];
indicesAreZeroBased = true;

dJ_entry = 1;
dJ_exit  = 1;
useMassWeightedAverage = false;

% Opciones visuales para ángulos
showAngleArcs = true;
showAngleValues = true;
arcRadiusFactor = 0.18;   % radio relativo de los arcos respecto a cx

saveFigures = true;
outBaseName = 'first_stage_classic_triangle_with_angles';
exportDPI = 300;

%% =========================
% ESTILO
% =========================
style.axisFont   = 18;
style.labelFont  = 22;
style.titleFont  = 24;
style.textFont   = 16;
style.arrowWidth = 2.0;
style.headSize   = 0.8;
style.arcWidth   = 1.3;

style.colorC = [0.85 0.20 0.10];   % absolutos c1 / c2
style.colorW = [0.10 0.55 0.10];   % relativos w2 / w3
style.colorU = [0.70 0.15 0.65];   % base U
style.colorAux = [0 0 0];          % líneas auxiliares / Δc_theta / c_x / ángulos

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
sm_jk     = double(S.sm_jk); %#ok<NASGU>
JLEE      = double(S.JLEE(:));
JTEE      = double(S.JTEE(:));
NROWS     = double(S.NROWS);
pitch_j   = double(S.pitch_j(:));
IM        = double(S.IM);
JM        = double(S.JM);
KM        = double(S.KM);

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

idxStator1 = find(rowType == "Stator", 1, 'first');
idxRotor1  = find(rowType == "Rotor",  1, 'first');
if isempty(idxStator1) || isempty(idxRotor1)
    error('No se han encontrado primer estátor y primer rotor.');
end

Jentry = max(JLEE - dJ_entry, 1);
Jexit  = min(JTEE + dJ_exit, JM);

%% =========================
% STREAM SURFACE A MIDSPAN
% =========================
r_mid = r_jk(:, Kmid);
theta_midspan = squeeze(theta_ijk(:, :, Kmid));

theta_lower = theta_midspan(IM, :) - pitch_j(:).';
theta_upper = theta_midspan(1,  :) + pitch_j(:).';
thetaRef = 0.5 * (max(theta_lower) + min(theta_upper));

%% =========================
% EXTRAER VELOCIDADES DE LA PRIMERA ETAPA
% =========================
% c2 / w2 : salida del estátor 1 = entrada del rotor 1
j = Jentry(idxRotor1);
[Vm_in, Cth_in, Wth_in] = averageVelocitiesAtStation( ...
    j, Kmid, vx, vr, vt_abs, vt_rel, theta_midspan, r_mid, thetaRef, useMassWeightedAverage);
U_in = Cth_in - Wth_in;

% c1 / w3 : salida del rotor 1
j = Jexit(idxRotor1);
[Vm_out, Cth_out, Wth_out] = averageVelocitiesAtStation( ...
    j, Kmid, vx, vr, vt_abs, vt_rel, theta_midspan, r_mid, thetaRef, useMassWeightedAverage);
U_out = Cth_out - Wth_out;

% Para el diagrama clásico usamos un cx y un U únicos de referencia
cx = 0.5 * (Vm_in + Vm_out);
U  = 0.5 * (U_in + U_out);

% Magnitudes tangenciales usadas en el diagrama clásico
w2x_draw = Cth_in  - U;     % componente tangencial de w2 en el polígono
w3x_draw = U - Cth_out;     % componente tangencial de w3 en el polígono

% Nodos del diagrama
A = [-w2x_draw, 0];      % superior izquierdo
B = [ w3x_draw, 0];      % superior derecho
D = [ 0,        cx];     % inferior izquierdo
C = [ U,        cx];     % inferior derecho

%% =========================
% ÁNGULOS DE FLUJO (respecto a dirección meridional)
% =========================
alpha2 = atan2d(abs(Cth_in),   cx);         % absoluto entrada rotor (c2)
beta2  = atan2d(abs(Cth_in-U), cx);         % relativo entrada rotor (w2)
alpha1 = atan2d(abs(Cth_out),  cx);         % absoluto salida rotor (c1)
beta3  = atan2d(abs(U-Cth_out),cx);         % relativo salida rotor (w3)

fprintf('--- First stage classic triangle with angles ---\n');
fprintf('alpha2 = %.3f deg\n', alpha2);
fprintf('beta2  = %.3f deg\n', beta2);
fprintf('alpha1 = %.3f deg\n', alpha1);
fprintf('beta3  = %.3f deg\n', beta3);

%% =========================
% FIGURA
% =========================
fig = figure('Color','w','Name','First stage classic velocity triangle with angles');
ax = axes(fig); hold(ax,'on'); box(ax,'on'); grid(ax,'on'); axis(ax,'equal');

% Lado superior: Delta c_theta
plot(ax, [A(1) B(1)], [A(2) B(2)], '-', 'Color', style.colorAux, 'LineWidth', 1.5);
drawArrow(ax, A(1), A(2), B(1), B(2), style.colorAux, 1.5, style.headSize, '-');
drawArrow(ax, B(1), B(2), A(1), A(2), style.colorAux, 1.5, style.headSize, '-');

% Lado inferior: U
plot(ax, [D(1) C(1)], [D(2) C(2)], '-', 'Color', style.colorU, 'LineWidth', style.arrowWidth);
drawArrow(ax, D(1), D(2), C(1), C(2), style.colorU, style.arrowWidth, style.headSize, '-');

% Lado izquierdo: w2
plot(ax, [A(1) D(1)], [A(2) D(2)], '-', 'Color', style.colorW, 'LineWidth', style.arrowWidth);
drawArrow(ax, A(1), A(2), D(1), D(2), style.colorW, style.arrowWidth, style.headSize, '-');

% Diagonal c2
plot(ax, [A(1) C(1)], [A(2) C(2)], '-', 'Color', style.colorC, 'LineWidth', style.arrowWidth);
drawArrow(ax, A(1), A(2), C(1), C(2), style.colorC, style.arrowWidth, style.headSize, '-');

% Diagonal w3
plot(ax, [D(1) B(1)], [D(2) B(2)], '-', 'Color', style.colorW, 'LineWidth', style.arrowWidth);
drawArrow(ax, D(1), D(2), B(1), B(2), style.colorW, style.arrowWidth, style.headSize, '-');

% Lado derecho: c1
plot(ax, [B(1) C(1)], [B(2) C(2)], '-', 'Color', style.colorC, 'LineWidth', style.arrowWidth);
drawArrow(ax, B(1), B(2), C(1), C(2), style.colorC, style.arrowWidth, style.headSize, '-');

% Líneas verticales auxiliares en extremos izquierdo y derecho
plot(ax, [A(1) A(1)], [A(2)-0.15*cx A(2)+0.15*cx], '-', 'Color', style.colorAux, 'LineWidth', 1.2);
plot(ax, [B(1) B(1)], [B(2)-0.15*cx B(2)+0.15*cx], '-', 'Color', style.colorAux, 'LineWidth', 1.2);

% Cota c_x a la derecha
x_cx = B(1) + 0.20 * max(abs([A(1),B(1),C(1),D(1),U]));
plot(ax, [x_cx x_cx], [0 cx], '-', 'Color', style.colorAux, 'LineWidth', 1.2);
drawArrow(ax, x_cx, 0, x_cx, cx, style.colorAux, 1.2, style.headSize, '-');

%% =========================
% ARCOS DE ÁNGULOS
% =========================
if showAngleArcs
    rArc = arcRadiusFactor * cx;

    % Lado izquierdo, ángulos respecto a vertical descendente en A
    drawAngleArc(ax, A, 90, 90-alpha2, rArc, style.colorAux, style.arcWidth);
    drawAngleArc(ax, A, 90, 90-beta2,  1.35*rArc, style.colorAux, style.arcWidth);

    % Lado derecho, ángulos respecto a vertical descendente en B
    drawAngleArc(ax, B, 90, 90+alpha1, rArc, style.colorAux, style.arcWidth);
    drawAngleArc(ax, B, 90, 90+beta3,  1.35*rArc, style.colorAux, style.arcWidth);
end

%% =========================
% ETIQUETAS
% =========================
text(ax, 0.5*(A(1)+B(1)), A(2)-0.10*cx, '$\Delta c_{\theta}$', ...
    'Interpreter','latex', 'FontSize', style.textFont, ...
    'HorizontalAlignment','center');

text(ax, 0.5*(D(1)+C(1)), D(2)+0.14*cx, '$U = r\Omega$', ...
    'Interpreter','latex', 'FontSize', style.textFont, ...
    'HorizontalAlignment','center');

text(ax, 0.5*(A(1)+C(1)), 0.5*(A(2)+C(2)) - 0.08*cx, '$c_2$', ...
    'Interpreter','latex', 'FontSize', style.textFont, 'Color', style.colorC, ...
    'HorizontalAlignment','center');

text(ax, 0.5*(A(1)+D(1)) - 0.06*U, 0.5*(A(2)+D(2)), '$w_2$', ...
    'Interpreter','latex', 'FontSize', style.textFont, 'Color', style.colorW, ...
    'HorizontalAlignment','center');

text(ax, 0.5*(D(1)+B(1)), 0.5*(D(2)+B(2)) - 0.05*cx, '$w_3$', ...
    'Interpreter','latex', 'FontSize', style.textFont, 'Color', style.colorW, ...
    'HorizontalAlignment','center');

text(ax, 0.5*(B(1)+C(1)) + 0.05*U, 0.5*(B(2)+C(2)), '$c_1$', ...
    'Interpreter','latex', 'FontSize', style.textFont, 'Color', style.colorC, ...
    'HorizontalAlignment','center');

text(ax, x_cx + 0.04*U, 0.5*cx, '$c_x$', ...
    'Interpreter','latex', 'FontSize', style.textFont, ...
    'HorizontalAlignment','left');

if showAngleValues
%     text(ax, A(1)-0.10*U, 0.22*cx, sprintf('$\\alpha_2 = %.1f^\
% \\circ$', alpha2), ...
%         'Interpreter','latex', 'FontSize', style.textFont-1, 'HorizontalAlignment','right');
%     text(ax, A(1)-0.10*U, 0.48*cx, sprintf('$\\beta_2 = %.1f^\
% \\circ$', beta2), ...
%         'Interpreter','latex', 'FontSize', style.textFont-1, 'HorizontalAlignment','right');
% 
%     text(ax, B(1)+0.10*U, 0.22*cx, sprintf('$\\alpha_1 = %.1f^\
% \\circ$', alpha1), ...
%         'Interpreter','latex', 'FontSize', style.textFont-1, 'HorizontalAlignment','left');
%     text(ax, B(1)+0.10*U, 0.48*cx, sprintf('$\\beta_3 = %.1f^\
% \\circ$', beta3), ...
%         'Interpreter','latex', 'FontSize', style.textFont-1, 'HorizontalAlignment','left');
else
    text(ax, A(1)-0.06*U, 0.18*cx, '$\alpha_2$', 'Interpreter','latex', 'FontSize', style.textFont, 'HorizontalAlignment','right');
    text(ax, A(1)-0.06*U, 0.44*cx, '$\beta_2$',  'Interpreter','latex', 'FontSize', style.textFont, 'HorizontalAlignment','right');
    text(ax, B(1)+0.06*U, 0.18*cx, '$\alpha_1$', 'Interpreter','latex', 'FontSize', style.textFont, 'HorizontalAlignment','left');
    text(ax, B(1)+0.06*U, 0.44*cx, '$\beta_3$',  'Interpreter','latex', 'FontSize', style.textFont, 'HorizontalAlignment','left');
end

xlabel(ax, 'Tangential direction', 'Interpreter','none', 'FontSize', style.labelFont);
ylabel(ax, 'Meridional direction ($c_x$ downward)', 'Interpreter','latex', 'FontSize', style.labelFont);
title(ax, '\textbf{First stage classical velocity triangle with flow angles}', 'Interpreter','latex', 'FontSize', style.titleFont);
set(ax, 'FontSize', style.axisFont, 'YDir', 'reverse');

% límites automáticos
xvals = [A(1), B(1), C(1), D(1), x_cx];
yvals = [A(2), B(2), C(2), D(2)];
dx = max(xvals) - min(xvals);
dy = max(yvals) - min(yvals);
if dx < 1e-9, dx = 1; end
if dy < 1e-9, dy = 1; end
xlim(ax, [min(xvals)-0.18*dx, max(xvals)+0.24*dx]);
ylim(ax, [min(yvals)-0.15*dy, max(yvals)+0.24*dy]);

% %% =========================
% % EXPORTACIÓN
% % =========================
% if saveFigures
%     exportgraphics(fig, [outBaseName '.png'], 'Resolution', exportDPI);
%     savefig(fig, [outBaseName '.fig']);
%     fprintf('[OK] Exportado %s.png y %s.fig\n', outBaseName, outBaseName);
% end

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

function drawArrow(ax, x0, y0, x1, y1, colorVec, lw, headSize, lineStyle)
    quiver(ax, x0, y0, x1-x0, y1-y0, 0, ...
        'Color', colorVec, ...
        'LineWidth', lw, ...
        'MaxHeadSize', headSize, ...
        'LineStyle', lineStyle);
end

function drawAngleArc(ax, center, ang1Deg, ang2Deg, radius, colorArc, lw)
    t = linspace(ang1Deg, ang2Deg, 60);
    x = center(1) + radius*cosd(t);
    y = center(2) + radius*sind(t);
    plot(ax, x, y, '-', 'Color', colorArc, 'LineWidth', lw);
end
