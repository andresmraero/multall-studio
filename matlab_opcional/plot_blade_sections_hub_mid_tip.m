%% plot_blade_sections_hub_mid_tip.m
% Plotea la geometría 2D de las secciones de álabe en:
%   - near hub
%   - midspan
%   - near tip
%
% a partir del .mat exportado desde MATLAB/Python.
%
% Requiere típicamente:
%   - x_jk        [JM x KM]
%   - r_jk        [JM x KM]
%   - theta_ijk   [IM x JM x KM]   (o rtheta_ijk)
%   - pitch_j     [JM x 1]         (o NBLADES)
%   - JLEE, JTEE, NROWS            (si no se usan filas manuales)
%   - IM, JM, KM
%
% La lógica geométrica sigue la misma idea del script 3D:
%   - toma las dos superficies I=1 e I=IM
%   - desplaza la cara I=IM una pitch para cerrar visualmente el perfil
%   - dibuja las secciones en x frente a coordenada circunferencial local
%
% Nota:
%   El script NO asigna suction/pressure side automáticamente.
%   Simplemente reconstruye el perfil usando las dos caras I=1 e I=IM.
%
% ------------------------------------------------------------

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';   % <-- cambia si quieres

% Filas: automático desde JLEE/JTEE o manual
useManualRows = false;
manualRows = [ ...
    26  96;  ...
    132 202; ...
    238 308; ...
    344 414; ...
    450 520; ...
    556 626  ...
];
indicesAreZeroBased = true;

% Selección de secciones spanwise
% Si sectionK está vacío, se usarán automáticamente los K definidos por sectionFractions.
sectionK = [];                   % ejemplo: [3, round(KM/2), KM-2]
sectionFractions = [0.0 0.50 1];  % near hub, midspan, near tip
sectionNames = {'Near hub','Midspan','Near tip'};

% Ajustes geométricos
shiftPressureByMinusPitch = true;   % misma lógica que el script 3D
centerEachSection = true;           % recentra la coordenada circunferencial local
closeProfileAtLETE = true;          % une LE y TE visualmente
useFilledPatch = false;             % true -> rellena perfil, false -> solo líneas

% Estilo
COLOR_STATOR = [1.00 0.55 0.00];   % naranja
COLOR_ROTOR  = [0.25 0.45 0.95];   % azul
lineWidth = 1.5;
edgeWidth = 1.2;
axisFont  = 14;
labelFont = 16;
titleFont = 18;
sgtitleFont = 20;

% Figura adicional: secciones superpuestas para ver twist
makeOverlayTwistFigure = true;

% Normalización / alineación para comparar secciones
overlayAlignAtLE = true;         % alinear todas las secciones en el LE
overlayNormalizeByChord = true;  % normalizar por cuerda
overlayShowCamber = false;       % dibujar línea media
overlayCloseLETE = true;         % cerrar visualmente LE y TE

% Colores de las tres secciones
overlayColors = [
    0.00 0.45 0.90   % near hub
    0.10 0.10 0.10   % midspan
    0.85 0.20 0.10   % near tip
];

% Exportación opcional
saveFigures = false;
outBaseName = 'blade_sections_hub_mid_tip';
exportDPI = 300;

%% =========================
% CARGA DE DATOS
% =========================
S = load(matfile);

requiredVars = {'x_jk','r_jk','IM','JM','KM'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

x_jk = double(S.x_jk);
r_jk = double(S.r_jk);
IM   = double(S.IM);
JM   = double(S.JM);
KM   = double(S.KM);

if isfield(S,'theta_ijk')
    theta_ijk = double(S.theta_ijk);
elseif isfield(S,'rtheta_ijk')
    rtheta_ijk = double(S.rtheta_ijk);
    Rsafe = repmat(reshape(max(r_jk,1e-30), [1 JM KM]), [IM 1 1]);
    theta_ijk = rtheta_ijk ./ Rsafe;
else
    error('No se encontró ni theta_ijk ni rtheta_ijk en %s', matfile);
end

if isfield(S,'pitch_j')
    pitch_j = double(S.pitch_j(:));
elseif isfield(S,'NBLADES')
    pitch_j = 2*pi ./ double(S.NBLADES(:));
else
    error('No se encontró pitch_j ni NBLADES en %s', matfile);
end

%% =========================
% FILAS A REPRESENTAR
% =========================
if useManualRows
    ROWS = manualRows;
else
    if ~(isfield(S,'JLEE') && isfield(S,'JTEE') && isfield(S,'NROWS'))
        error(['No hay JLEE/JTEE/NROWS en el .mat. ', ...
               'Activa useManualRows=true o exporta esas variables.']);
    end

    JLEE = double(S.JLEE(:));
    JTEE = double(S.JTEE(:));

    if indicesAreZeroBased
        JLEE = JLEE + 1;
        JTEE = JTEE + 1;
    end

    if numel(JLEE) ~= numel(JTEE)
        error('JLEE y JTEE no tienen la misma longitud.');
    end

    ROWS = [JLEE(:), JTEE(:)];
end

NROWS = size(ROWS,1);

%% =========================
% SECCIONES K A REPRESENTAR
% =========================
if isempty(sectionK)
    sectionK = round(sectionFractions * KM);
    sectionK = max(1, min(KM, sectionK));
end

sectionK = unique(sectionK(:).');
NSEC = numel(sectionK);

if numel(sectionNames) < NSEC
    sectionNames = arrayfun(@(k) sprintf('K = %d', k), sectionK, 'UniformOutput', false);
else
    sectionNames = sectionNames(1:NSEC);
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
% FIGURA PRINCIPAL: SUBPLOTS NROWS x NSEC
% =========================
fig = figure('Color','w','Name','Blade sections near hub, midspan and near tip');

statorCount = 0;
rotorCount  = 0;

for n = 1:NROWS
    % numeración por familia para título
    if rowType(n) == "Stator"
        statorCount = statorCount + 1;
        rowLabel = sprintf('Stator %d', statorCount);
        thisColor = COLOR_STATOR;
    else
        rotorCount = rotorCount + 1;
        rowLabel = sprintf('Rotor %d', rotorCount);
        thisColor = COLOR_ROTOR;
    end

    JLE = ROWS(n,1);
    JTE = ROWS(n,2);

    if JLE < 1 || JTE > JM || JLE >= JTE
        warning('Fila %d inválida: [%d,%d]. Se omite.', n, JLE, JTE);
        continue;
    end

    for s = 1:NSEC
        Ksec = sectionK(s);
        ax = subplot(NROWS, NSEC, (n-1)*NSEC + s);
        hold(ax,'on'); box(ax,'on'); grid(ax,'on'); axis(ax,'equal');

        try
            [x1, y1, x2, y2] = build_section_profile( ...
                x_jk, r_jk, theta_ijk, pitch_j, IM, JLE, JTE, Ksec, ...
                shiftPressureByMinusPitch, centerEachSection);

            if useFilledPatch
                xp = [x1(:); flipud(x2(:))];
                yp = [y1(:); flipud(y2(:))];
                patch(ax, xp, yp, thisColor, ...
                    'FaceAlpha',0.20, 'EdgeColor','none');
            end

            % curvas de las dos caras
            plot(ax, x1, y1, '-',  'Color', thisColor, 'LineWidth', lineWidth);
            plot(ax, x2, y2, '--', 'Color', thisColor, 'LineWidth', lineWidth);

            % cerrar LE/TE si se desea
            if closeProfileAtLETE
                plot(ax, [x1(1) x2(1)], [y1(1) y2(1)], '-', 'Color', thisColor, 'LineWidth', edgeWidth);
                plot(ax, [x1(end) x2(end)], [y1(end) y2(end)], '-', 'Color', thisColor, 'LineWidth', edgeWidth);
            end

        catch ME
            text(ax, 0.5, 0.5, sprintf('Error:\n%s', ME.message), ...
                'Units','normalized','HorizontalAlignment','center', ...
                'FontSize',10,'Color',[0.7 0 0]);
        end

        if n == 1
            title(ax, sprintf('%s | K = %d', sectionNames{s}, Ksec), ...
                'Interpreter','none','FontSize',titleFont-2);
        end

        if s == 1
            ylabel(ax, {rowLabel; 'Local circumferential coordinate'}, ...
                'Interpreter','none','FontSize',labelFont-2);
        end

        if n == NROWS
            xlabel(ax, 'Axial coordinate x', 'Interpreter','none', 'FontSize', labelFont-2);
        end

        set(ax,'FontSize',axisFont);
    end
end

sgtitle(sprintf('Blade sections from %s', matfile), ...
    'Interpreter','none', 'FontSize', sgtitleFont);

%% =========================
% FIGURAS SECUNDARIAS: UNA POR SECCIÓN
% =========================
for s = 1:NSEC
    Ksec = sectionK(s);
    figure('Color','w','Name',sprintf('Blade sections - %s', sectionNames{s}));

    nCols = 2;
    nRowsPlot = ceil(NROWS / nCols);

    statorCount = 0;
    rotorCount  = 0;

    for n = 1:NROWS
        if rowType(n) == "Stator"
            statorCount = statorCount + 1;
            rowLabel = sprintf('Stator %d', statorCount);
            thisColor = COLOR_STATOR;
        else
            rotorCount = rotorCount + 1;
            rowLabel = sprintf('Rotor %d', rotorCount);
            thisColor = COLOR_ROTOR;
        end

        JLE = ROWS(n,1);
        JTE = ROWS(n,2);

        subplot(nRowsPlot, nCols, n);
        hold on; box on; grid on; axis equal;

        if JLE < 1 || JTE > JM || JLE >= JTE
            title(sprintf('%s | invalid row indices', rowLabel), 'Interpreter','none');
            continue;
        end

        [x1, y1, x2, y2] = build_section_profile( ...
            x_jk, r_jk, theta_ijk, pitch_j, IM, JLE, JTE, Ksec, ...
            shiftPressureByMinusPitch, centerEachSection);

        if useFilledPatch
            xp = [x1(:); flipud(x2(:))];
            yp = [y1(:); flipud(y2(:))];
            patch(xp, yp, thisColor, 'FaceAlpha',0.20, 'EdgeColor','none');
        end

        plot(x1, y1, '-',  'Color', thisColor, 'LineWidth', lineWidth, 'DisplayName','I = 1');
        plot(x2, y2, '--', 'Color', thisColor, 'LineWidth', lineWidth, 'DisplayName','I = IM shifted');

        if closeProfileAtLETE
            plot([x1(1) x2(1)], [y1(1) y2(1)], '-', 'Color', thisColor, 'LineWidth', edgeWidth);
            plot([x1(end) x2(end)], [y1(end) y2(end)], '-', 'Color', thisColor, 'LineWidth', edgeWidth);
        end

        xlabel('Axial coordinate x','Interpreter','none');
        ylabel('Local circumferential coordinate','Interpreter','none');
        title(sprintf('%s | K = %d', rowLabel, Ksec), 'Interpreter','none');
        legend('Location','best');
        set(gca,'FontSize',axisFont);
    end

    sgtitle(sprintf('Blade sections at %s (K = %d)', sectionNames{s}, Ksec), ...
        'Interpreter','none','FontSize',sgtitleFont);
end

%% =========================
% FIGURA ADICIONAL: TRES SECCIONES SUPERPUESTAS POR ROW
% =========================
if makeOverlayTwistFigure
    figTwist = figure('Color','w','Name','Blade twist comparison by row');

    nCols = 2;
    nRowsPlot = ceil(NROWS / nCols);

    statorCount = 0;
    rotorCount  = 0;

    for n = 1:NROWS
        if rowType(n) == "Stator"
            statorCount = statorCount + 1;
            rowLabel = sprintf('Stator %d', statorCount);
        else
            rotorCount = rotorCount + 1;
            rowLabel = sprintf('Rotor %d', rotorCount);
        end

        JLE = ROWS(n,1);
        JTE = ROWS(n,2);

        ax = subplot(nRowsPlot, nCols, n);
        hold(ax,'on'); box(ax,'on'); grid(ax,'on'); axis(ax,'equal');

        if JLE < 1 || JTE > JM || JLE >= JTE
            title(ax, sprintf('%s | invalid row indices', rowLabel), 'Interpreter','latex');
            continue;
        end

        legendHandles = gobjects(NSEC,1);

        for s = 1:NSEC
            Ksec = sectionK(s);

            [x1, y1, x2, y2] = build_section_profile( ...
                x_jk, r_jk, theta_ijk, pitch_j, IM, JLE, JTE, Ksec, ...
                shiftPressureByMinusPitch, centerEachSection);

            % Alinear / normalizar para comparar twist
            [x1p, y1p, x2p, y2p, xc, yc] = prepare_overlay_section( ...
                x1, y1, x2, y2, overlayAlignAtLE, overlayNormalizeByChord);

            col = overlayColors(s,:);

            % Cara 1
            plot(ax, x1p, y1p, '-', 'Color', col, 'LineWidth', lineWidth);

            % Cara 2
            legendHandles(s) = plot(ax, x2p, y2p, '--', 'Color', col, ...
                'LineWidth', lineWidth, 'DisplayName', sectionNames{s});

            % Cerrar LE / TE
            if overlayCloseLETE
                plot(ax, [x1p(1) x2p(1)], [y1p(1) y2p(1)], '-', ...
                    'Color', col, 'LineWidth', edgeWidth);
                plot(ax, [x1p(end) x2p(end)], [y1p(end) y2p(end)], '-', ...
                    'Color', col, 'LineWidth', edgeWidth);
            end

            % Línea media opcional
            if overlayShowCamber
                plot(ax, xc, yc, ':', 'Color', col, 'LineWidth', 1.0);
            end
        end

        xlabel(ax, 'x/c ', 'Interpreter','latex', 'FontSize', labelFont-2);
        ylabel(ax, 'y/c ', 'Interpreter','latex', 'FontSize', labelFont-2);
        title(ax, sprintf('%s | hub-mid-tip overlay', rowLabel), ...
            'Interpreter','latex', 'FontSize', titleFont-2);

        legend(ax, legendHandles, sectionNames, 'Location','best', 'Interpreter','latex');
        set(ax,'FontSize',axisFont);
    end

    sgtitle('Overlay of near-hub, midspan and near-tip sections', ...
        'Interpreter','latex', 'FontSize', sgtitleFont);
end

% %% =========================
% % EXPORTACIÓN OPCIONAL
% % =========================
% if saveFigures
%     exportgraphics(fig, [outBaseName '.png'], 'Resolution', exportDPI);
%     savefig(fig, [outBaseName '.fig']);
%     fprintf('[OK] Exportado %s.png y %s.fig\n', outBaseName, outBaseName);
% end

%% =========================
% FUNCIONES LOCALES
% =========================
function [x1, y1, x2, y2] = build_section_profile( ...
    x_jk, r_jk, theta_ijk, pitch_j, IM, JLE, JTE, Ksec, ...
    shiftPressureByMinusPitch, centerEachSection)

    jr = JLE:JTE;

    xsec = x_jk(jr, Ksec);
    rsec = r_jk(jr, Ksec);

    % dos caras del perfil en la sección Ksec
    th1 = squeeze(theta_ijk(1,  jr, Ksec)).';
    th2 = squeeze(theta_ijk(IM, jr, Ksec)).';

    % pitch local medio en la fila
    pitch_local = mean(pitch_j(jr));

    % desplazar la cara I=IM una pitch, como en el script 3D
    if shiftPressureByMinusPitch
        th2_shift = th2 - pitch_local;
    else
        th2_shift = th2 + pitch_local;
    end

    % coordenada circunferencial local ~ r * theta
    y1_raw = rsec(:) .* th1(:);
    y2_raw = rsec(:) .* th2_shift(:);

    if centerEachSection
        yref = 0.5 * (mean(y1_raw,'omitnan') + mean(y2_raw,'omitnan'));
        y1 = y1_raw - yref;
        y2 = y2_raw - yref;
    else
        y1 = y1_raw;
        y2 = y2_raw;
    end

    x1 = xsec(:);
    x2 = xsec(:);
end

function [x1p, y1p, x2p, y2p, xc, yc] = prepare_overlay_section( ...
    x1, y1, x2, y2, alignAtLE, normalizeByChord)
% Prepara una sección para superponerla con otras:
%   - alinea en LE
%   - opcionalmente normaliza por cuerda
%   - NO rota la sección, para conservar el twist (stagger)

    % LE y TE como punto medio entre ambas caras
    LE = [0.5*(x1(1) + x2(1)), 0.5*(y1(1) + y2(1))];
    TE = [0.5*(x1(end) + x2(end)), 0.5*(y1(end) + y2(end))];

    chord = hypot(TE(1)-LE(1), TE(2)-LE(2));
    if chord < 1e-12
        chord = 1.0;
    end

    x1p = x1(:);
    y1p = y1(:);
    x2p = x2(:);
    y2p = y2(:);

    if alignAtLE
        x1p = x1p - LE(1);
        y1p = y1p - LE(2);
        x2p = x2p - LE(1);
        y2p = y2p - LE(2);
    end

    if normalizeByChord
        x1p = x1p / chord;
        y1p = y1p / chord;
        x2p = x2p / chord;
        y2p = y2p / chord;
    end

    xc = 0.5*(x1p + x2p);
    yc = 0.5*(y1p + y2p);
end