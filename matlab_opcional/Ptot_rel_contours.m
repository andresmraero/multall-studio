%% plot_p0loss_streamsurface_fixedscale.m
clear; clc; close all;

%% =========================
% AJUSTES
% =========================
matfile = 'multall_export_tip.mat';

spanList = [0.05, 0.95];   % hub / tip
plotMode = 'loss';         % 'p0' o 'loss'

nLevels = 120;
nExtraPitches = 1;
showBladeLines = true;

colormapName = 'turbo';
indicesAreZeroBased = true;

%% =========================
% ESTILO
% =========================
style.axisFont = 18;
style.labelFont = 22;
style.titleFont = 24;
style.colorbarFont = 16;

style.activeColor = [0 0 0];
style.inactiveColor = [0.45 0.45 0.45];
style.activeLineWidth = 1.8;
style.inactiveLineWidth = 0.9;

%% =========================
% CARGA DATOS
% =========================
S = load(matfile);

p0_rel = double(S.p0_rel);
theta_ijk = double(S.theta_ijk);
r_jk      = double(S.r_jk);
sm_jk     = double(S.sm_jk);

IM = double(S.IM);
JM = double(S.JM);
KM = double(S.KM);

JLEE = double(S.JLEE(:));
JTEE = double(S.JTEE(:));
NROWS = double(S.NROWS);

if indicesAreZeroBased
    JLEE = JLEE + 1;
    JTEE = JTEE + 1;
end

pitch_j = double(S.pitch_j(:));

%% =========================
% PRECOMPUTAR CAMPOS (clave para escala fija)
%% =========================
Zall = cell(numel(spanList),1);
geom = cell(numel(spanList),1);

for iSpan = 1:numel(spanList)

    spanFrac = spanList(iSpan);
    Ksel = max(1, min(KM, round(1 + spanFrac*(KM-1))));

    theta_sel = squeeze(theta_ijk(:,:,Ksel));
    P0rel = squeeze(p0_rel(:,:,Ksel));

    % campo
    if strcmp(plotMode,'p0')
        Zplot = P0rel;

    else
        p0_ref = mean(S.p0_rel(:,1,:),'all');
        Zplot = (p0_ref - P0rel)/p0_ref;
        Zplot(Zplot<0)=0;
    end

    Zall{iSpan} = Zplot;

    % guardar geometría
    geom{iSpan}.theta = theta_sel;
    geom{iSpan}.Ksel = Ksel;
end

% 🔥 ESCALA GLOBAL
Zmin_global = min(cellfun(@(x) min(x(:)), Zall));
Zmax_global = max(cellfun(@(x) max(x(:)), Zall));

if strcmp(plotMode,'loss')
    Zmax_global = prctile(cell2mat(Zall),99);
end

%% =========================
% LOOP PLOTEO
%% =========================
for iSpan = 1:numel(spanList)

    spanFrac = spanList(iSpan);
    Ksel = geom{iSpan}.Ksel;

    sm_sel = sm_jk(:,Ksel);
    r_sel  = r_jk(:,Ksel);
    theta_sel = geom{iSpan}.theta;
    Zplot = Zall{iSpan};

    % coordenadas
    theta_lower = theta_sel(IM,:) - pitch_j(:).';
    theta_upper = theta_sel(1,:) + pitch_j(:).';
    thetaRef = 0.5*(max(theta_lower)+min(theta_upper));

    Xss = repmat(sm_sel(:).',IM,1);
    Yss = repmat(r_sel(:).',IM,1).*(theta_sel-thetaRef);

    % límites
    xMinChan = min(Xss(:));
    xMaxChan = max(Xss(:));

    yMinPlot=inf; yMaxPlot=-inf;
    for m=-nExtraPitches:nExtraPitches
        Ytile = Yss + repmat((r_sel(:).*pitch_j(:)*m).',IM,1);
        yMinPlot=min(yMinPlot,min(Ytile(:)));
        yMaxPlot=max(yMaxPlot,max(Ytile(:)));
    end

    %% FIGURA
    figure('Name',sprintf('Span %.0f%%',spanFrac*100),'Color','w');
    hold on; grid on; box on;

    plotPitchContours(Xss,Yss,Zplot,r_sel,pitch_j,nExtraPitches,nLevels);

    colormap(colormapName);
    cb = colorbar;
    cb.FontSize = style.colorbarFont;

    % 🔥 MISMA ESCALA
    caxis([Zmin_global max(Zmax_global)]);

    if strcmp(plotMode,'p0')
        cb.Label.String = '$p_{0,rel}$';
    else
        cb.Label.String = 'Loss coefficient';
    end
    cb.Label.Interpreter='latex';

    % ✅ MISMAS PALAS (idéntico estilo que antes)
    if showBladeLines
        plotPlotallStyleBladeHalves( ...
            JLEE,JTEE,"Rotor", ...
            theta_sel,thetaRef,r_sel,sm_sel,IM,pitch_j,nExtraPitches,style);
    end

    xlim([xMinChan xMaxChan]);
    ylim([yMinPlot yMaxPlot]);

    xlabel('Meridional coordinate','Interpreter','latex','FontSize',style.labelFont);
    ylabel('Pitchwise coordinate','Interpreter','latex','FontSize',style.labelFont);

    if strcmp(plotMode,'p0')
        title(sprintf('\\textbf{$p_{0,rel}$ at %.0f\\%% span}',spanFrac*100), ...
            'Interpreter','latex','FontSize',style.titleFont);
    else
        title(sprintf('\\textbf{Loss at %.0f\\%% span}',spanFrac*100), ...
            'Interpreter','latex','FontSize',style.titleFont);
    end

    set(gca,'FontSize',style.axisFont);
end
%% ======================================
% MEDIA DE PÉRDIDAS A LO LARGO DE LA MÁQUINA
%% ======================================

p0_ref_global = mean(S.p0_rel(:,1,:),'all');

Loss = (p0_ref_global - P0rel) / p0_ref_global;
Loss(Loss < 0) = 0;

% promedio en pitch (dirección I)
loss_streamwise = mean(Loss, 1);   % tamaño JM

% plot
figure;
plot(sm_sel, loss_streamwise, 'LineWidth',2);
grid on;
xlabel('Meridional coordinate');
ylabel('Mean loss');
title(sprintf('Loss evolution at %.0f%% span', spanFrac*100));

%% ======================================
% MEDIA DE PÉRDIDAS (REFERENCIA GLOBAL)
%% ======================================

% referencia global (IMPORTANTE)
p0_ref_global = mean(S.p0_rel(:,1,:),'all');

% pérdidas locales
Loss = (p0_ref_global - P0rel) / p0_ref_global;

% limpiar numéricamente
Loss(Loss < 0) = 0;

% media en el plano
loss_mean = mean(Loss(:));

fprintf('Span %.0f%% -> mean loss = %.4f\n', spanFrac*100, loss_mean);


%% =========================
% FUNCIONES (idénticas PLOTALL)
%% =========================

function plotPitchContours(X,Y,Z,r_mid,pitch_j,nExtraPitches,nLevels)

levels = linspace(min(Z(:)),max(Z(:)),nLevels);

[IMloc,~] = size(X);

for m=-nExtraPitches:nExtraPitches
    dY = repmat((r_mid(:).*pitch_j(:)*m).',IMloc,1);
    contourf(X,Y+dY,Z,levels,'LineColor','none');
end
end


function plotPlotallStyleBladeHalves(JLEE,JTEE,activeFamily, ...
    theta_midspan,thetaRef,r_mid,sm_mid,IM,pitch_j,nExtraPitches,style)

for n=1:numel(JLEE)

    jle=JLEE(n); jte=JTEE(n);
    jr=jle:jte;
    xline=sm_mid(jr).';

    y_I1  = r_mid(jr)'.*(theta_midspan(1,jr)-thetaRef);
    y_IIM = r_mid(jr)'.*(theta_midspan(IM,jr)-thetaRef);

    y_IIM_lower = r_mid(jr)'.*(theta_midspan(IM,jr)-pitch_j(jr)'-thetaRef);
    y_I1_upper  = r_mid(jr)'.*(theta_midspan(1,jr)+pitch_j(jr)'-thetaRef);

    if mod(n,2)==0
        col=style.activeColor; lw=style.activeLineWidth;
    else
        col=style.inactiveColor; lw=style.inactiveLineWidth;
    end

    for m=-nExtraPitches:nExtraPitches
        shift = r_mid(jr)'.*pitch_j(jr)'*m;

        plotClosedHalfBlade(xline,y_IIM_lower+shift,y_I1+shift,col,lw);
        plotClosedHalfBlade(xline,y_IIM+shift,y_I1_upper+shift,col,lw);
    end
end
end


function plotClosedHalfBlade(xline,yside1,yside2,color,lw)

plot(xline,yside1,'Color',color,'LineWidth',lw);
plot(xline,yside2,'Color',color,'LineWidth',lw);

plot([xline(1) xline(1)],[yside1(1) yside2(1)],'Color',color,'LineWidth',lw);
plot([xline(end) xline(end)],[yside1(end) yside2(end)],'Color',color,'LineWidth',lw);
end

