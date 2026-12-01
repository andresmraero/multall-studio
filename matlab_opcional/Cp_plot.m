%% plot_cp_surface_distribution_meridional_rowwise.m
% Plotea la distribución superficial de Cp a lo largo de la coordenada
% meridional del álabe para cada fila (statores y rotores), pero
% calculando Cp con las CONDICIONES DE REFERENCIA DE CADA ROW,
% no con una referencia absoluta/global de toda la máquina.
%
% Definición usada por fila:
%   Cp_row = (p_surface - p_ref_row) / (pt_ref_row - p_ref_row)
%
% donde:
%   - p_ref_row  = presión estática de referencia en la entrada de esa fila
%   - pt_ref_row = presión total de referencia en la entrada de esa fila
%
% En modo 'auto':
%   - stator -> usa presión total absoluta de la fila
%   - rotor  -> usa presión total relativa de la fila
%
% Requiere en el .mat, además de JLEE/JTEE/sm_jk, un campo de presión estática
% y, según el modo, campos de presión total absoluta y/o relativa.
%
% El script busca varios nombres candidatos de variables en el .mat.
% Si no encuentra una variable necesaria, lanza un error claro.
%
% ------------------------------------------------------------

clear; clc; close all;

%% =========================
% AJUSTES DE USUARIO
% =========================
matfile = 'multall_export.mat';   % <-- cambia si quieres
Kref = [];                          % [] = midspan automático
normalizeMeridional = true;         % true -> s_m* entre 0 y 1
lineWidth = 1.8;
markerSize = 5;

% Modo de Cp:
%   'auto' - > stator usa pt_abs de esa fila, rotor usa pt_rel de esa fila
%   'abs'  - > usar pt_abs para todas las filas
%   'rel'  - > usar pt_rel para todas las filas
cpMode = 'auto';

% Estación de referencia para la fila:
% jRef = JLE - dJ_ref  (entrada de la fila)
dJ_ref = 1;

% Promedio usado para definir p_ref_row y pt_ref_row en la entrada de la fila
%   false -> media simple en I a jRef,Kref
%   true  -> promedio ponderado por flujo meridional si está disponible
useMassWeightedReference = false;

% Guardar CSV por fila
saveCSV = false;

%% =========================
% CARGA DE DATOS
% =========================
S = load(matfile);

requiredVars = {'JLEE','JTEE','NROWS','IM','JM','KM','sm_jk'};
for k = 1:numel(requiredVars)
    if ~isfield(S, requiredVars{k})
        error('Falta la variable "%s" en %s', requiredVars{k}, matfile);
    end
end

% IMPORTANTE:
% JLEE/JTEE suelen venir desde Python en 0-based -> convertir a MATLAB 1-based
JLEE = double(S.JLEE(:)) + 1;
JTEE = double(S.JTEE(:)) + 1;

NROWS = double(S.NROWS);
IM = double(S.IM);
JM = double(S.JM);
KM = double(S.KM);
sm_jk = double(S.sm_jk);

if isempty(Kref)
    Kref = round(KM/2);
end
if Kref < 1 || Kref > KM
    error('Kref=%d fuera de rango. KM=%d', Kref, KM);
end

%% =========================
% BUSCAR VARIABLES DE PRESIÓN DISPONIBLES
% =========================
% Presión estática local en el campo (necesaria)
pStaticCandidates = {'pstat','pstat_ijk','p_static','p_ijk','p','ps_ijk','pstat_abs'};
[pStaticField, pStaticName] = getFirstExistingField(S, pStaticCandidates);
if isempty(pStaticField)
    error(['No se encontró un campo de presión estática en %s. ', ...
           'Candidatos buscados: %s'], matfile, strjoin(pStaticCandidates, ', '));
end

% Presión total absoluta (necesaria si cpMode=''abs'' o para statores en ''auto'')
pTotAbsCandidates = {'pstag_abs','pt_abs','pstag','pstag_ijk','pt_ijk','po_abs','p0_abs'};
[pTotAbsField, pTotAbsName] = getFirstExistingField(S, pTotAbsCandidates);

% Presión total relativa (necesaria si cpMode=''rel'' o para rotores en ''auto'')
pTotRelCandidates = {'pstag_rel','pt_rel','po_rel','p0_rel','porel_ijk','pt_rel_ijk'};
[pTotRelField, pTotRelName] = getFirstExistingField(S, pTotRelCandidates);

% Campo opcional para ponderación por flujo meridional
vxField = [];
vrField = [];
if isfield(S,'vx') && isfield(S,'vr')
    vxField = double(S.vx);
    vrField = double(S.vr);
end

fprintf('Usando presión estática: %s\n', pStaticName);
if ~isempty(pTotAbsField), fprintf('Usando pt absoluta:   %s\n', pTotAbsName); end
if ~isempty(pTotRelField), fprintf('Usando pt relativa:   %s\n', pTotRelName); end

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
% FIGURA 1: SUBPLOTS DE TODAS LAS FILAS (Cp row-wise)
% Máximo 4 subplots por figura; crear figuras adicionales según sea necesario
% =========================
maxPerFig = 4;
nFigs = ceil(NROWS / maxPerFig);

titleFontSize = 20;
axisLabelFontSize = 16;
legendFontSize = 14;
subplotTitleFontSize = 14;

rowIdx = 1;
statorCounterGlobal = 0;
rotorCounterGlobal  = 0;

for f = 1:nFigs
    nLeft = NROWS - (f-1)*maxPerFig;
    thisN = min(maxPerFig, nLeft);
    nCols = 2;
    nRowsPlot = ceil(thisN / nCols);

    figure('Name', sprintf('Cp surface distributions (rows %d-%d)', rowIdx, rowIdx+thisN-1), 'Color','w');

    for s = 1:thisN
        n = rowIdx;
        subplot(nRowsPlot, nCols, s);
        hold on; grid on; box on;

        jle = JLEE(n);
        jte = JTEE(n);

        if jle < 1 || jte > JM || jle >= jte
            title(sprintf('Row %d: índices no válidos', n), 'FontSize', subplotTitleFontSize, 'Interpreter', 'latex');
            rowIdx = rowIdx + 1;
            continue;
        end

        jrange = jle:jte;

        % Coordenada meridional local de la fila
        sm = sm_jk(jrange, Kref);
        sm = sm(:);

        if normalizeMeridional
            sm_plot = (sm - sm(1)) ./ (sm(end) - sm(1));
            xlabelStr = 'Meridional coordinate fraction';
        else
            sm_plot = sm;
            xlabelStr = 'Meridional coordinate $s_m$';
        end

        % Referencia de la fila en su entrada
        [p_ref_row, pt_ref_row, cpLabel] = getRowReference( ...
            n, rowType(n), jle, dJ_ref, Kref, pStaticField, pTotAbsField, pTotRelField, ...
            cpMode, useMassWeightedReference, vxField, vrField);

        % Presión sobre superficies I=1 e I=IM
        p_side_1 = squeeze(pStaticField(1,  jrange, Kref)).';
        p_side_2 = squeeze(pStaticField(IM, jrange, Kref)).';

        denom = pt_ref_row - p_ref_row;
        if abs(denom) < 1e-12
            warning('Row %d: denominador ~ 0 al calcular Cp. Se omite.', n);
            title(sprintf('%s %d | denominador ~ 0', rowType(n), n), 'Interpreter','latex', 'FontSize', subplotTitleFontSize);
            rowIdx = rowIdx + 1;
            continue;
        end

        cp_side_1 = (p_side_1 - p_ref_row) ./ denom;
        cp_side_2 = (p_side_2 - p_ref_row) ./ denom;

        % La suction side se identifica como la que tiene Cp medio más bajo
        if mean(cp_side_1, 'omitnan') < mean(cp_side_2, 'omitnan')
            cp_suction  = cp_side_1;
            cp_pressure = cp_side_2;
        else
            cp_suction  = cp_side_2;
            cp_pressure = cp_side_1;
        end

        plot(sm_plot, cp_suction,  '-o', ...
            'LineWidth', lineWidth, 'MarkerSize', markerSize, ...
            'DisplayName', 'Suction side');

        plot(sm_plot, cp_pressure, '-s', ...
            'LineWidth', lineWidth, 'MarkerSize', markerSize, ...
            'DisplayName', 'Pressure side');

        xlabel(xlabelStr, 'FontSize', axisLabelFontSize, 'Interpreter', 'latex');
        ylabel('$C_p$','FontSize',axisLabelFontSize,'Rotation',0,'Interpreter','latex');

        % Ajustar numeración para mostrar stator 1..N y rotor 1..N por separado
        if rowType(n) == "Stator"
            statorCounterGlobal = statorCounterGlobal + 1;
            rowLabelStr = sprintf('Stator %d', statorCounterGlobal);
        else
            rotorCounterGlobal = rotorCounterGlobal + 1;
            rowLabelStr = sprintf('Rotor %d', rotorCounterGlobal);
        end

        title(sprintf('%s', rowLabelStr), ...
            'Interpreter', 'latex', 'FontSize', subplotTitleFontSize);

        hLeg = legend('Location','best');
        set(hLeg, 'FontSize', legendFontSize, 'Interpreter', 'latex');
        set(gca,'FontSize',axisLabelFontSize-2);

        rowIdx = rowIdx + 1;
    end

    sgtitle(sprintf('Surface distributions of $C_p$ - %d stages - Rows %d to %d', NROWS/2, rowIdx-thisN, rowIdx-1), ...
        'FontSize', titleFontSize,'Interpreter','latex');
end
%% =========================
% FIGURA 2: TODAS LAS ROWS ENCADENADAS EN COORDENADA MERIDIONAL GLOBAL
% =========================
figure('Name','Cp surface distribution - all rows chained (row-wise reference)','Color','w');
hold on; grid on; box on;

sm_global = sm_jk(:, Kref);
if normalizeMeridional
    sm_global_plot = (sm_global - sm_global(1)) ./ (sm_global(end) - sm_global(1));
    xlabelStr = 'Global meridional coordinate fraction';
else
    sm_global_plot = sm_global;
    xlabelStr = 'Global meridional coordinate $s_m$';
end

statorCount = 0;
rotorCount  = 0;

for n = 1:NROWS
    jle = JLEE(n);
    jte = JTEE(n);

    if jle < 1 || jte > JM || jle >= jte
        continue;
    end

    jrange = jle:jte;
    sm_plot = sm_global_plot(jrange);

    [p_ref_row, pt_ref_row, ~] = getRowReference( ...
        n, rowType(n), jle, dJ_ref, Kref, pStaticField, pTotAbsField, pTotRelField, ...
        cpMode, useMassWeightedReference, vxField, vrField);

    denom = pt_ref_row - p_ref_row;
    if abs(denom) < 1e-12
        continue;
    end

    p_side_1 = squeeze(pStaticField(1,  jrange, Kref)).';
    p_side_2 = squeeze(pStaticField(IM, jrange, Kref)).';

    cp_side_1 = (p_side_1 - p_ref_row) ./ denom;
    cp_side_2 = (p_side_2 - p_ref_row) ./ denom;

    if mean(cp_side_1, 'omitnan') < mean(cp_side_2, 'omitnan')
        cp_suction  = cp_side_1;
        cp_pressure = cp_side_2;
    else
        cp_suction  = cp_side_2;
        cp_pressure = cp_side_1;
    end

    if rowType(n) == "Stator"
        statorCount = statorCount + 1;
        rowLabel = sprintf('Stator %d', statorCount);
    else
        rotorCount = rotorCount + 1;
        rowLabel = sprintf('Rotor %d', rotorCount);
    end

    plot(sm_plot, cp_suction, '-', ...
        'LineWidth', lineWidth, ...
        'DisplayName', [rowLabel ' suction']);
    plot(sm_plot, cp_pressure, '--', ...
        'LineWidth', lineWidth, ...
        'DisplayName', [rowLabel ' pressure']);
end

xlabelHandle = xlabel(xlabelStr, 'Interpreter','latex');
ylabelHandle = ylabel('$C_p$','FontSize',18,'Rotation',0, 'Interpreter','latex');
set(xlabelHandle,'FontSize',18);
set(ylabelHandle,'FontSize',18);

title('\textbf{Surface distribution of $C_p$ along global meridional coordinate (row-wise reference)}', ...
    'FontSize',24,'Interpreter','latex');

hLeg = legend('Location','bestoutside');
set(hLeg,'FontSize',15,'Interpreter','latex');
set(gca,'FontSize',18);

%% =========================
% OPCIONAL: EXPORTAR CSV
% =========================
if saveCSV
    outdir = 'cp_surface_distributions_rowwise';
    if ~exist(outdir,'dir')
        mkdir(outdir);
    end

    for n = 1:NROWS
        jle = JLEE(n);
        jte = JTEE(n);
        if jle < 1 || jte > JM || jle >= jte
            continue;
        end
        jrange = jle:jte;

        sm = sm_jk(jrange, Kref);
        sm = sm(:);
        if normalizeMeridional
            sm_plot = (sm - sm(1)) ./ (sm(end) - sm(1));
        else
            sm_plot = sm;
        end

        [p_ref_row, pt_ref_row, cpLabel] = getRowReference( ...
            n, rowType(n), jle, dJ_ref, Kref, pStaticField, pTotAbsField, pTotRelField, ...
            cpMode, useMassWeightedReference, vxField, vrField);

        denom = pt_ref_row - p_ref_row;
        if abs(denom) < 1e-12
            continue;
        end

        p_side_1 = squeeze(pStaticField(1,  jrange, Kref)).';
        p_side_2 = squeeze(pStaticField(IM, jrange, Kref)).';

        cp_side_1 = (p_side_1 - p_ref_row) ./ denom;
        cp_side_2 = (p_side_2 - p_ref_row) ./ denom;

        if mean(cp_side_1, 'omitnan') < mean(cp_side_2, 'omitnan')
            cp_suction  = cp_side_1;
            cp_pressure = cp_side_2;
        else
            cp_suction  = cp_side_2;
            cp_pressure = cp_side_1;
        end

        T = table(jrange(:), sm(:), sm_plot(:), cp_suction(:), cp_pressure(:), ...
            repmat(p_ref_row,numel(jrange),1), repmat(pt_ref_row,numel(jrange),1), ...
            'VariableNames', {'J','sm','sm_plot','cp_suction','cp_pressure','p_ref_row','pt_ref_row'});

        fname = fullfile(outdir, sprintf('cp_rowwise_%s_%02d_K%03d_%s.csv', ...
            lower(char(rowType(n))), n, Kref, cpLabel));
        writetable(T, fname);
    end
end

%% =========================
% FUNCIONES LOCALES
% =========================
function [field, fieldName] = getFirstExistingField(S, candidates)
    field = [];
    fieldName = '';
    for i = 1:numel(candidates)
        if isfield(S, candidates{i})
            field = double(S.(candidates{i}));
            fieldName = candidates{i};
            return;
        end
    end
end

function [p_ref_row, pt_ref_row, cpLabel] = getRowReference( ...
    n, rowType, jle, dJ_ref, Kref, pStaticField, pTotAbsField, pTotRelField, ...
    cpMode, useMassWeightedReference, vxField, vrField)

    jRef = max(jle - dJ_ref, 1);

    if useMassWeightedReference && ~isempty(vxField) && ~isempty(vrField)
        vx_line = squeeze(vxField(:, jRef, Kref));
        vr_line = squeeze(vrField(:, jRef, Kref));
        w = sqrt(vx_line.^2 + vr_line.^2);
        w = max(w, 1e-12);
    else
        w = [];
    end

    p_ref_row = weightedMeanLine(squeeze(pStaticField(:, jRef, Kref)), w);

    switch lower(cpMode)
        case 'abs'
            if isempty(pTotAbsField)
                error('cpMode=''abs'' pero no existe un campo de presión total absoluta en el .mat.');
            end
            pt_ref_row = weightedMeanLine(squeeze(pTotAbsField(:, jRef, Kref)), w);
            cpLabel = 'cp_abs';

        case 'rel'
            if isempty(pTotRelField)
                error('cpMode=''rel'' pero no existe un campo de presión total relativa en el .mat.');
            end
            pt_ref_row = weightedMeanLine(squeeze(pTotRelField(:, jRef, Kref)), w);
            cpLabel = 'cp_rel';

        case 'auto'
            if rowType == "Stator"
                if isempty(pTotAbsField)
                    error('Fila %d es stator, pero no existe un campo de presión total absoluta en el .mat.', n);
                end
                pt_ref_row = weightedMeanLine(squeeze(pTotAbsField(:, jRef, Kref)), w);
                cpLabel = 'cp_abs';
            else
                if isempty(pTotRelField)
                    error('Fila %d es rotor, pero no existe un campo de presión total relativa en el .mat.', n);
                end
                pt_ref_row = weightedMeanLine(squeeze(pTotRelField(:, jRef, Kref)), w);
                cpLabel = 'cp_rel';
            end

        otherwise
            error('cpMode debe ser ''auto'', ''abs'' o ''rel''.');
    end
end

function m = weightedMeanLine(x, w)
    x = x(:);
    if isempty(w)
        m = mean(x, 'omitnan');
    else
        w = w(:);
        mask = isfinite(x) & isfinite(w) & (w > 0);
        if ~any(mask)
            m = mean(x, 'omitnan');
        else
            m = sum(x(mask).*w(mask)) / sum(w(mask));
        end
    end
end
