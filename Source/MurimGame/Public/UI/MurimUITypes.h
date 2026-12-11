#pragma once

#include "CoreMinimal.h"
#include "Layout/Margin.h"
#include "MurimUITypes.generated.h"

UENUM(BlueprintType)
enum class EMurimControlState : uint8
{
	Idle = 0,
	Hover = 1,
	Pressed = 2,
	Selected = 3,
	Disabled = 4
};

UENUM(BlueprintType)
enum class EMurimControlType : uint8
{
	ActionButton = 0,
	ClockToggle = 1,
	CompassButton = 2,
	CheckboxToggle = 3,
	Dropdown = 4,
	Slider = 5
};

UENUM(BlueprintType)
enum class EMurimCursorVisualState : uint8
{
	Default = 0,
	CameraDrag = 1
};

UENUM(BlueprintType)
enum class EMurimSettingsTab : uint8
{
	Display = 0,
	Graphics = 1,
	Camera = 2,
	ControlsReference = 3
};

/** Non-color + tonal visual specification for a single interactive control state (ART-014, AC-021). */
USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimControlVisualSpec
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	EMurimControlState State = EMurimControlState::Idle;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BackgroundColor = FLinearColor(0.118f, 0.110f, 0.102f, 0.92f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BorderColor = FLinearColor(0.769f, 0.635f, 0.404f, 1.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor TextColor = FLinearColor(0.953f, 0.925f, 0.878f, 1.0f);

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	float BorderWidthPx = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	float CornerRadiusPx = 3.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString NonColorMarker;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString FrameTexturePath;
};

/** Read-only Controls Reference row (F-06, ART-013). */
USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimControlsRefRow
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString Keycap;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString ActionLabel;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString ContextLabel;
};

/** Parsed UIThemeConfig.json payload with compiled Dark Lacquer-Ink Slate defaults (ART_README §3.2). */
USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimUIThemeConfig
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	int32 SchemaVersion = 1;

	// Dark Lacquer-Ink Slate palette (DEC-042 Family 4 Option B, ART_README §3.2)
	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor PanelSlate = FLinearColor(0.0137f, 0.0116f, 0.0103f, 0.92f); // #1E1C1A

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor HoverSlate = FLinearColor(0.0252f, 0.0212f, 0.0176f, 0.96f); // #2C2824

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor PressedInk = FLinearColor(0.0075f, 0.0065f, 0.0056f, 0.98f); // #141210

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor WarmIvoryText = FLinearColor(0.905f, 0.839f, 0.745f, 1.0f); // #F3ECE0

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BrightIvoryHighlight = FLinearColor(0.965f, 0.922f, 0.855f, 1.0f); // #FBF6EE

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BronzeGold = FLinearColor(0.552f, 0.361f, 0.136f, 1.0f); // #C4A267

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BronzeGoldHighlight = FLinearColor(0.799f, 0.610f, 0.305f, 1.0f); // #E6CD96

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor BronzeGoldShadow = FLinearColor(0.205f, 0.127f, 0.045f, 1.0f); // #7D643C

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor CinnabarSeal = FLinearColor(0.539f, 0.044f, 0.024f, 1.0f); // #C23B2B

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor CinnabarBrightRim = FLinearColor(0.745f, 0.084f, 0.051f, 1.0f); // #E05240

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FLinearColor DisabledMutedSlate = FLinearColor(0.235f, 0.212f, 0.181f, 0.75f); // #857F76

	// Typography
	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString DisplayFontPath = TEXT("/Game/UI/Fonts/MurimDisplay.MurimDisplay");

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	FString BodyFontPath = TEXT("/Game/UI/Fonts/MurimBody.MurimBody");

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	int32 DisplayTitlePt = 42;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	int32 DisplayModalHeaderPt = 28;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	int32 BodyHudPt = 16;

	UPROPERTY(BlueprintReadOnly, Category = "Murim|UI")
	int32 BodySmallPt = 14;

	// 9-slice margins (ART_README §3.2)
	FMargin TitlePanelMargin = FMargin(0.125f);
	FMargin ModalFrameMargin = FMargin(0.125f);
	FMargin PrimaryBtnMargin = FMargin(0.08f, 0.28f, 0.08f, 0.28f);
	FMargin HudBarMargin = FMargin(0.04f, 0.28f, 0.04f, 0.28f);
	FMargin StateFrameMargin = FMargin(0.14f, 0.26f, 0.14f, 0.26f);
	FMargin KeycapBadgeMargin = FMargin(0.20f);
	FMargin SliderTrackMargin = FMargin(0.10f, 0.35f, 0.10f, 0.35f);

	// Pivots and cursor hotspots (ART_README §3.2)
	FVector2D SunMoonDialPivot = FVector2D(0.5, 0.5);
	FVector2D CompassNeedlePivot = FVector2D(0.5, 0.5);
	FVector2D CursorDefaultHotspot = FVector2D(0.0625, 0.0625);
	FVector2D CursorCameraDragHotspot = FVector2D(0.5, 0.5);
	FVector2D CursorSizePx = FVector2D(64.0, 64.0);

	// Contracted UI texture paths (/Game/UI/Textures/...)
	FString TitleWordmarkPath = TEXT("/Game/UI/Textures/Title/T_UI_TitleWordmark.T_UI_TitleWordmark");
	FString TitlePanelPath = TEXT("/Game/UI/Textures/Title/T_UI_TitlePanel.T_UI_TitlePanel");
	FString PrimaryButtonFramePath = TEXT("/Game/UI/Textures/Title/T_UI_PrimaryBtnFrame.T_UI_PrimaryBtnFrame");

	FString HudBarFramePath = TEXT("/Game/UI/Textures/HUD/T_UI_HudBarFrame.T_UI_HudBarFrame");
	FString SunMoonDialBgPath = TEXT("/Game/UI/Textures/HUD/T_UI_SunMoonDialBg.T_UI_SunMoonDialBg");
	FString SunMoonDialNeedlePath = TEXT("/Game/UI/Textures/HUD/T_UI_SunMoonDialNeedle.T_UI_SunMoonDialNeedle");
	FString MenuIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Menu.T_UI_Icon_Menu");

	FString SeasonSpringIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Season_Spring.T_UI_Icon_Season_Spring");
	FString SeasonSummerIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Season_Summer.T_UI_Icon_Season_Summer");
	FString SeasonAutumnIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Season_Autumn.T_UI_Icon_Season_Autumn");
	FString SeasonWinterIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Season_Winter.T_UI_Icon_Season_Winter");

	FString WeatherClearIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Weather_Clear.T_UI_Icon_Weather_Clear");
	FString WeatherMistIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Weather_Mist.T_UI_Icon_Weather_Mist");
	FString WeatherRainIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Weather_Rain.T_UI_Icon_Weather_Rain");
	FString WeatherSnowIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Weather_Snow.T_UI_Icon_Weather_Snow");

	FString ClockPauseIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Clock_Pause.T_UI_Icon_Clock_Pause");
	FString ClockNormalIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Clock_Normal.T_UI_Icon_Clock_Normal");
	FString ClockFastIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Clock_Fast.T_UI_Icon_Clock_Fast");
	FString ClockFastestIconPath = TEXT("/Game/UI/Textures/HUD/T_UI_Icon_Clock_Fastest.T_UI_Icon_Clock_Fastest");

	FString CompassBasePath = TEXT("/Game/UI/Textures/Panels/T_UI_CompassBase.T_UI_CompassBase");
	FString CompassNeedlePath = TEXT("/Game/UI/Textures/Panels/T_UI_CompassNeedle.T_UI_CompassNeedle");
	FString ModalFramePath = TEXT("/Game/UI/Textures/Panels/T_UI_ModalFrame.T_UI_ModalFrame");
	FString DividerLinePath = TEXT("/Game/UI/Textures/Panels/T_UI_DividerLine.T_UI_DividerLine");
	FString KeycapBadgePath = TEXT("/Game/UI/Textures/Panels/T_UI_KeycapBadge.T_UI_KeycapBadge");
	FString CursorDefaultPath = TEXT("/Game/UI/Textures/Panels/T_UI_Cursor_Default.T_UI_Cursor_Default");
	FString CursorCameraDragPath = TEXT("/Game/UI/Textures/Panels/T_UI_Cursor_CameraDrag.T_UI_Cursor_CameraDrag");

	FString StateIdlePath = TEXT("/Game/UI/Textures/States/T_UI_State_Idle.T_UI_State_Idle");
	FString StateHoverPath = TEXT("/Game/UI/Textures/States/T_UI_State_Hover.T_UI_State_Hover");
	FString StatePressedPath = TEXT("/Game/UI/Textures/States/T_UI_State_Pressed.T_UI_State_Pressed");
	FString StateSelectedPath = TEXT("/Game/UI/Textures/States/T_UI_State_Selected.T_UI_State_Selected");
	FString StateDisabledPath = TEXT("/Game/UI/Textures/States/T_UI_State_Disabled.T_UI_State_Disabled");
	FString CheckboxOffPath = TEXT("/Game/UI/Textures/States/T_UI_Checkbox_Off.T_UI_Checkbox_Off");
	FString CheckboxOnPath = TEXT("/Game/UI/Textures/States/T_UI_Checkbox_On.T_UI_Checkbox_On");
	FString DropdownArrowPath = TEXT("/Game/UI/Textures/States/T_UI_DropdownArrow.T_UI_DropdownArrow");
	FString SliderTrackPath = TEXT("/Game/UI/Textures/States/T_UI_SliderTrack.T_UI_SliderTrack");
	FString SliderThumbPath = TEXT("/Game/UI/Textures/States/T_UI_SliderThumb.T_UI_SliderThumb");

	// Additive v0.1.4 Graphics & Camera labels (compiled fallbacks keep schemaVersion: 1 compat)
	FString GraphicsTabLabel = TEXT("Graphics");
	FString QualityPresetLabel = TEXT("Quality Preset");
	FString UpscalerModeLabel = TEXT("Upscaler / AA");
	FString RenderScaleLabel = TEXT("Render Scale");
	FString SharpnessLabel = TEXT("Upscaler Sharpness");

	FString CameraTabLabel = TEXT("Camera");
	FString EdgePanLabel = TEXT("Screen-Edge Panning");
	FString ZoomToCursorLabel = TEXT("Zoom to Cursor");
	FString AutoPitchOnZoomLabel = TEXT("Auto-Adjust Pitch on Zoom");
	FString InvertOrbitYawLabel = TEXT("Invert Mouse Orbit");
	FString InvertPitchTiltLabel = TEXT("Invert Mouse Tilt");
	FString SensitivityLabel = TEXT("Camera Sensitivity");
	FString SmoothingLabel = TEXT("Camera Smoothing");
};
