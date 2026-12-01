%% plot_blade_rows_full_annulus_with_hub.m
% Máquina completa + hub sólido

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';

indicesAreZeroBased = true;

viewMode = '3d';

% 🔥 máquina completa
replicateFullAnnulus = true;
maxBladesToPlot = 80;

% 🔥 HUB
showHub = true;
hubColor = [0.6 0.6 0.6];
hubAlpha = 1;
nThetaHub = 120;

% Estilo
COLOR_STATOR = [1.00 0.55 0.00];
COLOR_ROTOR  = [0.25 0.45 0.95];
EDGE_COLOR   = 'none';
FACE_ALPHA   = 1.0;

axisFont  = 16;
labelFont = 18;
titleFont = 20;

%% =========================
% CARGA DATOS
% =========================
S = load(matfile);

Xjk = double(S.x_jk);
Rjk = double(S.r_jk);
IM  = double(S.IM);
JM  = double(S.JM);
KM  = double(S.KM);

if isfield(S,'theta_ijk')
    THETA = double(S.theta_ijk);
else
    RTH = double(S.rtheta_ijk);
    Rsafe = repmat(reshape(max(Rjk,1e-30),[1 JM KM]),[IM 1 1]);
    THETA = RTH ./ Rsafe;
end

if isfield(S,'pitch_j')
    pitch_j = double(S.pitch_j(:));
else
    pitch_j = 2*pi ./ double(S.NBLADES(:));
end

JLEE = double(S.JLEE(:));
JTEE = double(S.JTEE(:));

if indicesAreZeroBased
    JLEE = JLEE + 1;
    JTEE = JTEE + 1;
end

ROWS = [JLEE(:), JTEE(:)];
nRows = size(ROWS,1);

%% =========================
% FIGURA
% =========================
figure('Color','w');
ax = axes;
hold on; grid on; axis equal;

xlabel('$x$','Interpreter','latex','FontSize',labelFont);
ylabel('$r\cos\theta$','Interpreter','latex','FontSize',labelFont);
zlabel('$r\sin\theta$','Interpreter','latex','FontSize',labelFont);

title('\textbf{Full annulus turbine with hub}','Interpreter','latex','FontSize',titleFont);

set(gca,'FontSize',axisFont);

allPts = [];

%% =========================
% LOOP FILAS
% =========================
for iRow = 1:nRows

    JLE = ROWS(iRow,1);
    JTE = ROWS(iRow,2);

    pitch_here = pitch_j(JLE);

    [X1,Y1,Z1,F1] = build_surface_from_side(Xjk,Rjk,THETA,1,JLE,JTE);
    [X2,Y2,Z2,F2] = build_surface_from_side(Xjk,Rjk,THETA,IM,JLE,JTE);

    % cerrar perfil
    [X2,Y2,Z2] = rotate_surface_about_x(X2,Y2,Z2,-pitch_here);

    if mod(iRow,2)==1
        thisColor = COLOR_STATOR;
    else
        thisColor = COLOR_ROTOR;
    end

    Nblades = round(2*pi / pitch_here);

    if replicateFullAnnulus
        Ncopies = min(Nblades, maxBladesToPlot);
    else
        Ncopies = 1;
    end

    for ib = 0:(Ncopies-1)

        angle = ib * pitch_here;

        [X1r,Y1r,Z1r] = rotate_surface_about_x(X1,Y1,Z1,angle);
        [X2r,Y2r,Z2r] = rotate_surface_about_x(X2,Y2,Z2,angle);

        patch(ax,'Vertices',[X1r(:),Y1r(:),Z1r(:)],'Faces',F1, ...
            'FaceColor',thisColor,'EdgeColor',EDGE_COLOR,'FaceAlpha',FACE_ALPHA);

        patch(ax,'Vertices',[X2r(:),Y2r(:),Z2r(:)],'Faces',F2, ...
            'FaceColor',thisColor,'EdgeColor',EDGE_COLOR,'FaceAlpha',FACE_ALPHA);

        allPts = [allPts;
            X1r(:),Y1r(:),Z1r(:);
            X2r(:),Y2r(:),Z2r(:)];
    end
end

%% =========================
% HUB
% =========================
if showHub && ~isempty(allPts)

    xmin = min(allPts(:,1));
    xmax = max(allPts(:,1));

    r_all = sqrt(allPts(:,2).^2 + allPts(:,3).^2);

    % ligeramente reducido para evitar penetraciones
    r_hub = 1 * min(r_all);

    x_hub = linspace(xmin, xmax, 50);
    theta_hub = linspace(0, 2*pi, nThetaHub);

    [Xhub, Thub] = meshgrid(x_hub, theta_hub);

    Rhub = r_hub * ones(size(Xhub));

    Yhub = Rhub .* cos(Thub);
    Zhub = Rhub .* sin(Thub);

    surf(ax, Xhub, Yhub, Zhub, ...
        'FaceColor', hubColor, ...
        'EdgeColor', 'none', ...
        'FaceAlpha', hubAlpha);
end

%% =========================
% VISTA
% =========================
switch lower(viewMode)
    case 'xy'
        view([0 0]);
    case 'xz'
        view([0 90]);
    otherwise
        view(3);
end

camlight headlight;
lighting gouraud;

%% =========================
% FUNCIONES
% =========================

function [X,Y,Z,F] = build_surface_from_side(Xjk,Rjk,THETA,iIdx,JLE,JTE)
    X = Xjk(JLE:JTE,:);
    R = Rjk(JLE:JTE,:);
    TH = squeeze(THETA(iIdx,JLE:JTE,:));

    Y = R .* cos(TH);
    Z = R .* sin(TH);

    F = build_faces_regular_grid(size(X,1), size(X,2));
end

function F = build_faces_regular_grid(nj,nk)
    F = zeros((nj-1)*(nk-1),4);
    c = 1;
    for j = 1:nj-1
        for k = 1:nk-1
            p0 = sub2ind([nj nk],j,k);
            p1 = sub2ind([nj nk],j,k+1);
            p2 = sub2ind([nj nk],j+1,k+1);
            p3 = sub2ind([nj nk],j+1,k);
            F(c,:) = [p0 p1 p2 p3];
            c = c+1;
        end
    end
end

function [Xr,Yr,Zr] = rotate_surface_about_x(X,Y,Z,angle)
    c = cos(angle);
    s = sin(angle);
    Xr = X;
    Yr = c*Y - s*Z;
    Zr = s*Y + c*Z;
end