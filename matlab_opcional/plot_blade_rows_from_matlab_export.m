%% plot_blade_rows_from_matlab_export.m
% Reconstruye y plotea la geometría 3D de las filas de álabes a partir
% del .mat exportado desde MATLAB/Python (sin leer grid_out directamente).
%
% Inspirado en tu script Python con PyVista, pero usando exclusivamente
% variables del .mat exportado:
%   - x_jk
%   - r_jk
%   - theta_ijk   (o rtheta_ijk si no existe theta_ijk)
%   - pitch_j     (o NBLADES)
%   - JLEE, JTEE, NROWS (si existen)
%
% Qué hace:
%   1) reconstruye cada fila con las superficies I=1 e I=IM
%   2) desplaza la superficie I=IM una pitch para cerrar el perfil
%   3) colorea estátores y rotores
%   4) opcionalmente añade cotas simples:
%        - L    = longitud axial realmente representada
%        - h_s1 = span de la primera fila
%        - h_rN = span de la última fila
%
% Si tu .mat guarda JLEE/JTEE en 0-based (como en el exportador Python),
% este script lo corrige automáticamente.

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';  % <-- cambia si quieres

% Si quieres forzar filas manualmente (formato MATLAB 1-based):
useManualRows = false;
manualRows = [ ...
    26  96;  ...
    132 202; ...
    238 308; ...
    344 414; ...
    450 520; ...
    556 626  ...
];

% Si JLEE/JTEE vienen del exportador Python:
indicesAreZeroBased = true;

% Vista inicial: 'xy' o 'xz' o '3d'
viewMode = '3d';

showDimensions = true;

% Estilo
COLOR_STATOR = [1.00 0.55 0.00];   % naranja
COLOR_ROTOR  = [0.25 0.45 0.95];   % azul
EDGE_COLOR   = 'none';
FACE_ALPHA   = 1.0;

axisFont  = 16;
labelFont = 18;
titleFont = 20;


% =========================
% AJUSTE MANUAL DE POSICIÓN DE COTAS
% =========================

% --- Cota axial L ---
LdimY = 0.6;                    % coordenada y donde dibujar la línea L en vista xz
LlabelOffset = [-0.1, -0.01, 0.0]; 
% [dx, dy, dz] aplicado al texto de L

% --- Etiquetas de span ---
hs1LabelOffset = [-0.05, 0.015, 0.0];   % [dx, dy, dz]
hrNLabelOffset = [-0.05, 0.010, 0.0];   % [dx, dy, dz]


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

Xjk = double(S.x_jk);           % [JM x KM]
Rjk = double(S.r_jk);           % [JM x KM]
IM  = double(S.IM);
JM  = double(S.JM);
KM  = double(S.KM);

% theta_ijk preferido; si no existe, reconstruir con rtheta_ijk / r_jk
if isfield(S,'theta_ijk')
    THETA = double(S.theta_ijk);   % [IM x JM x KM]
elseif isfield(S,'rtheta_ijk')
    RTH = double(S.rtheta_ijk);
    Rsafe = repmat(reshape(max(Rjk,1e-30), [1 JM KM]), [IM 1 1]);
    THETA = RTH ./ Rsafe;
else
    error('No se encontró ni theta_ijk ni rtheta_ijk en %s', matfile);
end

% pitch_j
if isfield(S,'pitch_j')
    pitch_j = double(S.pitch_j(:));   % [JM x 1]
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

nRows = size(ROWS,1);

%% =========================
% FIGURA
% =========================
fig = figure('Color','w','Name','Blade rows from matlab export');
ax = axes(fig);
hold(ax,'on'); box(ax,'on'); grid(ax,'on');
axis(ax,'equal');
set(ax,'FontSize',axisFont);

xlabel(ax,'$x$','Interpreter','latex','FontSize',labelFont);
ylabel(ax,'$r\cos\theta$','Interpreter','latex','FontSize',labelFont);
zlabel(ax,'$r\sin\theta$','Interpreter','latex','FontSize',labelFont);
title(ax,'\textbf{Meridional view of the two-stage turbine}', ...
    'Interpreter','latex','FontSize',titleFont);

% Set axis ticks to increment by 0.05 for x, y, z based on current limits
xl = xlim(ax); yl = ylim(ax); zl = zlim(ax);
xticks(ax, ceil(xl(1)/0.05)*0.05 : 0.05 : floor(xl(2)/0.05)*0.05);
yticks(ax, ceil(yl(1)/0.05)*0.05 : 0.05 : floor(yl(2)/0.05)*0.05);
zticks(ax, ceil(zl(1)/0.05)*0.05 : 0.05 : floor(zl(2)/0.05)*0.05);

rowMeshes = cell(nRows,1);
allPts = [];

for iRow = 1:nRows
    JLE = ROWS(iRow,1);
    JTE = ROWS(iRow,2);

    if JLE < 1 || JTE > JM || JLE >= JTE
        warning('Fila %d inválida: [%d,%d]. Se omite.', iRow, JLE, JTE);
        continue;
    end

    pitch_here = pitch_j(JLE);

    [X1,Y1,Z1,F1] = build_surface_from_side(Xjk,Rjk,THETA,1,JLE,JTE);
    [X2,Y2,Z2,F2] = build_surface_from_side(Xjk,Rjk,THETA,IM,JLE,JTE);

    % Desplazar la cara I=IM una pitch para "cerrar" el sólido
    [X2,Y2,Z2] = rotate_surface_about_x(X2,Y2,Z2,-pitch_here);

    if mod(iRow,2)==1
        thisColor = COLOR_STATOR;
    else
        thisColor = COLOR_ROTOR;
    end

    h1 = patch(ax,'Vertices',[X1(:),Y1(:),Z1(:)],'Faces',F1, ...
        'FaceColor',thisColor,'EdgeColor',EDGE_COLOR,'FaceAlpha',FACE_ALPHA);
    h2 = patch(ax,'Vertices',[X2(:),Y2(:),Z2(:)],'Faces',F2, ...
        'FaceColor',thisColor,'EdgeColor',EDGE_COLOR,'FaceAlpha',FACE_ALPHA);

    rowMeshes{iRow} = struct('h1',h1,'h2',h2, ...
                             'X1',X1,'Y1',Y1,'Z1',Z1, ...
                             'X2',X2,'Y2',Y2,'Z2',Z2, ...
                             'JLE',JLE,'JTE',JTE);

    allPts = [allPts; X1(:),Y1(:),Z1(:); X2(:),Y2(:),Z2(:)]; %#ok<AGROW>
end

validRows = find(~cellfun(@isempty,rowMeshes));

if isempty(validRows)
    error('No se ha podido construir ninguna fila válida.');
end

%% =========================
% DIMENSIONES BÁSICAS
% =========================
if showDimensions
    xmin = min(allPts(:,1)); xmax = max(allPts(:,1));
    ymin = min(allPts(:,2)); ymax = max(allPts(:,2));
    zmin = min(allPts(:,3)); zmax = max(allPts(:,3));

    % Longitud axial REALMENTE representada en la figura
    L = xmax - xmin;

    % span de la primera y de la última fila representadas
    firstIdx = validRows(1);
    lastIdx  = validRows(end);

    h_s1 = compute_span_from_rowmesh(rowMeshes{firstIdx});
    h_rN = compute_span_from_rowmesh(rowMeshes{lastIdx});

    sizeRef = max([xmax-xmin, ymax-ymin, zmax-zmin] + eps);
    offset = 0.09 * sizeRef;

    switch lower(viewMode)
        case 'xy'
            xL = [xmin xmax];
            yL = [ymin-offset ymin-offset];
            zL = [0 0];
            plot3(ax,xL,yL,zL,'r-','LineWidth',2);

            text(ax, ...
                xmax + LlabelOffset(1), ...
                ymin-offset + LlabelOffset(2), ...
                0 + LlabelOffset(3), ...
                sprintf('L = %.3f m', L), ...
                'Interpreter','tex', ...
                'FontSize', labelFont-2, ...
                'Color', 'r', ...
                'HorizontalAlignment', 'left');

        case 'xz'
            xL = [xmin xmax];
            yL = [LdimY LdimY];
            zL = [zmin-offset zmin-offset];
            plot3(ax,xL,yL,zL,'r-','LineWidth',2);

            text(ax, ...
                xmax + LlabelOffset(1), ...
                LdimY + LlabelOffset(2), ...
                zmin-offset + LlabelOffset(3), ...
                sprintf('L = %.3f m', L), ...
                'Interpreter','tex', ...
                'FontSize', labelFont-2, ...
                'Color', 'r', ...
                'HorizontalAlignment', 'left');

        otherwise
            xL = [xmin xmax];
            yL = [ymin-offset ymin-offset];
            zL = [zmin zmin];
            plot3(ax,xL,yL,zL,'r-','LineWidth',2);

            text(ax, ...
                xmax + LlabelOffset(1), ...
                ymin-offset + LlabelOffset(2), ...
                zmin + LlabelOffset(3), ...
                sprintf('L = %.3f m', L), ...
                'Interpreter','tex', ...
                'FontSize', labelFont-2, ...
                'Color', 'r', ...
                'HorizontalAlignment', 'left');
    end

    plot_span_dimension(ax,rowMeshes{firstIdx},h_s1,[0 0.55 0], ...
        [xmin xmax ymin ymax zmin zmax],labelFont-2,'h_{s1}',viewMode,hs1LabelOffset);

    plot_span_dimension(ax,rowMeshes{lastIdx},h_rN,[0 0 1], ...
        [xmin xmax ymin ymax zmin zmax],labelFont-2,'h_{rN}',viewMode,hrNLabelOffset);
end

%% =========================
% LEYENDA
% =========================
hStat = plot3(ax,nan,nan,nan,'s','MarkerFaceColor',COLOR_STATOR,'MarkerEdgeColor',COLOR_STATOR,'MarkerSize',10);
hRot  = plot3(ax,nan,nan,nan,'s','MarkerFaceColor',COLOR_ROTOR,'MarkerEdgeColor',COLOR_ROTOR,'MarkerSize',10);
legend(ax,[hStat,hRot],{'Stator','Rotor'}, ...
    'Interpreter','latex','FontSize',labelFont-2,'Location','best');

%% =========================
% VISTA
% =========================
switch lower(viewMode)
    case 'xy'
        view(ax,[0 0]);
    case 'xz'
        view(ax,[0 90]);
    otherwise
        view(ax,3);
end

camlight(ax,'headlight');
lighting(ax,'gouraud');

%% =========================
% FUNCIONES LOCALES
% =========================
function [X,Y,Z,F] = build_surface_from_side(Xjk,Rjk,THETA,iIdx,JLE,JTE)
    % Construye una superficie [nj x KM] para un lado i=1 o i=IM
    X = Xjk(JLE:JTE, :);
    R = Rjk(JLE:JTE, :);
    TH = squeeze(THETA(iIdx, JLE:JTE, :));   % [nj x KM]

    Y = R .* cos(TH);
    Z = R .* sin(TH);

    nj = size(X,1);
    nk = size(X,2);
    F = build_faces_regular_grid(nj,nk);
end

function F = build_faces_regular_grid(nj,nk)
    % Devuelve caras cuadriláteras para patch sobre una malla regular [nj x nk]
    nFaces = (nj-1)*(nk-1);
    F = zeros(nFaces,4);
    c = 1;
    for j = 1:nj-1
        for k = 1:nk-1
            p0 = sub2ind([nj nk], j,   k  );
            p1 = sub2ind([nj nk], j,   k+1);
            p2 = sub2ind([nj nk], j+1, k+1);
            p3 = sub2ind([nj nk], j+1, k  );
            F(c,:) = [p0 p1 p2 p3];
            c = c + 1;
        end
    end
end

function [Xr,Yr,Zr] = rotate_surface_about_x(X,Y,Z,angle)
    % Rota una superficie alrededor del eje x
    c = cos(angle);
    s = sin(angle);
    Xr = X;
    Yr = c.*Y - s.*Z;
    Zr = s.*Y + c.*Z;
end

function h = compute_span_from_rowmesh(rowmesh)
    pts = [rowmesh.X1(:), rowmesh.Y1(:), rowmesh.Z1(:); ...
           rowmesh.X2(:), rowmesh.Y2(:), rowmesh.Z2(:)];
    r = sqrt(pts(:,2).^2 + pts(:,3).^2);
    h = max(r) - min(r);
end

function plot_span_dimension(ax,rowmesh,hval,color,lims,fontSize,labelText,viewMode,labelOffset)
    pts = [rowmesh.X1(:), rowmesh.Y1(:), rowmesh.Z1(:); ...
           rowmesh.X2(:), rowmesh.Y2(:), rowmesh.Z2(:)];

    r = sqrt(pts(:,2).^2 + pts(:,3).^2);

    [~,iMin] = min(r);
    [~,iMax] = max(r);

    pRoot = pts(iMin,:);
    pTip  = pts(iMax,:);

    plot3(ax, ...
        [pRoot(1) pTip(1)], ...
        [pRoot(2) pTip(2)], ...
        [pRoot(3) pTip(3)], ...
        '-', 'Color', color, 'LineWidth', 2);

    labelPos = pTip;

    switch lower(viewMode)
        case 'xy'
            labelPos(2) = lims(4) + 0.05*(lims(4)-lims(3) + eps);
        case 'xz'
            labelPos(3) = lims(6) + 0.05*(lims(6)-lims(5) + eps);
        otherwise
            labelPos(2) = lims(4) + 0.05*(lims(4)-lims(3) + eps);
    end

    % aplicar offset manual
    labelPos = labelPos + labelOffset;

    text(ax, labelPos(1), labelPos(2), labelPos(3), ...
        sprintf('%s = %.3f m', labelText, hval), ...
        'Interpreter', 'tex', ...
        'FontSize', fontSize, ...
        'Color', color, ...
        'HorizontalAlignment', 'left');
end