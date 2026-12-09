#include "UI/MurimCompassWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimCameraRig.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"
#include "UI/MurimUIStyleHelper.h"

UMurimCompassWidget::UMurimCompassWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	bConsumesPointerForHud = true;
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
}

void UMurimCompassWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	UCanvasPanel* RootCanvas =
	    WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("CompassRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CompassSizer"));
	Sizer->SetWidthOverride(104.0f);
	Sizer->SetHeightOverride(104.0f);
	if (UCanvasPanelSlot* SizerSlot = RootCanvas->AddChildToCanvas(Sizer))
	{
		SizerSlot->SetAnchors(FAnchors(0.985f, 0.015f, 0.985f, 0.015f));
		SizerSlot->SetAlignment(FVector2D(1.0f, 0.0f));
		SizerSlot->SetAutoSize(true);
	}

	CompassBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CompassBorder"));
	CompassBorder->SetPadding(FMargin(4.0f));
	CompassBorder->SetVisibility(ESlateVisibility::Visible);
	Sizer->AddChild(CompassBorder);

	CompassButton = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), TEXT("CompassButton"));
	CompassBorder->SetContent(CompassButton);

	UOverlay* DialOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("CompassOverlay"));
	CompassButton->SetContent(DialOverlay);

	CompassBaseImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CompassBase"));
	CompassNeedleImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CompassNeedle"));
	NorthLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("CompassNorthLabel"), TEXT("N"), 12, true);

	if (UOverlaySlot* BaseSlot = DialOverlay->AddChildToOverlay(CompassBaseImage))
	{
		BaseSlot->SetHorizontalAlignment(HAlign_Fill);
		BaseSlot->SetVerticalAlignment(VAlign_Fill);
	}
	if (UOverlaySlot* NeedleSlot = DialOverlay->AddChildToOverlay(CompassNeedleImage))
	{
		NeedleSlot->SetHorizontalAlignment(HAlign_Fill);
		NeedleSlot->SetVerticalAlignment(VAlign_Fill);
	}
	if (UOverlaySlot* NSlot = DialOverlay->AddChildToOverlay(NorthLabelText))
	{
		NSlot->SetHorizontalAlignment(HAlign_Center);
		NSlot->SetVerticalAlignment(VAlign_Top);
	}
}

void UMurimCompassWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (CompassBaseImage)
	{
		CompassBaseImage->SetBrush(
		    Helper->MakeImageBrush(Theme.CompassBasePath, FVector2D(92.0, 92.0), FLinearColor::White));
	}
	if (CompassNeedleImage)
	{
		CompassNeedleImage->SetBrush(
		    Helper->MakeImageBrush(Theme.CompassNeedlePath, FVector2D(92.0, 92.0), FLinearColor::White));
		CompassNeedleImage->SetRenderTransformPivot(Theme.CompassNeedlePivot);
	}
	if (NorthLabelText)
	{
		NorthLabelText->SetColorAndOpacity(FSlateColor(Theme.CinnabarBrightRim));
	}
	bNeedleSynced = false;
	ApplyCompassState(CurrentState);
}

void UMurimCompassWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (!CachedCameraRig.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
			{
				CachedCameraRig = GM->GetCameraRig();
			}
		}
	}

	if (CompassButton)
	{
		CompassButton->OnClicked.AddUniqueDynamic(this, &UMurimCompassWidget::ClickCompass);
		CompassButton->OnHovered.AddUniqueDynamic(this, &UMurimCompassWidget::HandleHovered);
		CompassButton->OnUnhovered.AddUniqueDynamic(this, &UMurimCompassWidget::HandleUnhovered);
		CompassButton->OnPressed.AddUniqueDynamic(this, &UMurimCompassWidget::HandlePressed);
		CompassButton->OnReleased.AddUniqueDynamic(this, &UMurimCompassWidget::HandleReleased);
	}
	SyncFromCameraRig();
}

void UMurimCompassWidget::NativeDestruct()
{
	if (CompassButton)
	{
		CompassButton->OnClicked.RemoveAll(this);
		CompassButton->OnHovered.RemoveAll(this);
		CompassButton->OnUnhovered.RemoveAll(this);
		CompassButton->OnPressed.RemoveAll(this);
		CompassButton->OnReleased.RemoveAll(this);
	}
	Super::NativeDestruct();
}

void UMurimCompassWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (const AMurimCameraRig* Rig = CachedCameraRig.Get())
	{
		UpdateFromCameraYaw(static_cast<float>(Rig->GetPose().YawDeg));
	}
}

void UMurimCompassWidget::SetCameraRig(AMurimCameraRig* InRig)
{
	CachedCameraRig = InRig;
	SyncFromCameraRig();
}

void UMurimCompassWidget::SyncFromCameraRig()
{
	if (const AMurimCameraRig* Rig = CachedCameraRig.Get())
	{
		UpdateFromCameraYaw(static_cast<float>(Rig->GetPose().YawDeg));
	}
}

void UMurimCompassWidget::UpdateFromCameraYaw(float CameraYawDeg)
{
	const float NewNeedleAngleDeg = -CameraYawDeg;
	if (bNeedleSynced && FMath::IsNearlyEqual(NewNeedleAngleDeg, CurrentNeedleAngleDeg, 0.01f))
	{
		return;
	}
	CurrentNeedleAngleDeg = NewNeedleAngleDeg;
	bNeedleSynced = true;
	if (CompassNeedleImage)
	{
		CompassNeedleImage->SetRenderTransformPivot(GetStyleHelper()->GetTheme().CompassNeedlePivot);
		CompassNeedleImage->SetRenderTransformAngle(CurrentNeedleAngleDeg);
	}
}

void UMurimCompassWidget::ClickCompass()
{
	if (AMurimCameraRig* Rig = CachedCameraRig.Get())
	{
		Rig->RequestNorthReset();
	}
	else if (UWorld* World = GetWorld())
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			if (AMurimCameraRig* GMFoundRig = GM->GetCameraRig())
			{
				CachedCameraRig = GMFoundRig;
				GMFoundRig->RequestNorthReset();
			}
		}
	}
}

void UMurimCompassWidget::HandleHovered()
{
	ApplyCompassState(EMurimControlState::Hover);
}

void UMurimCompassWidget::HandleUnhovered()
{
	ApplyCompassState(EMurimControlState::Idle);
}

void UMurimCompassWidget::HandlePressed()
{
	ApplyCompassState(EMurimControlState::Pressed);
}

void UMurimCompassWidget::HandleReleased()
{
	ApplyCompassState(EMurimControlState::Idle);
}

void UMurimCompassWidget::ApplyCompassState(EMurimControlState NewState)
{
	CurrentState = NewState;
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	if (CompassBorder)
	{
		CompassBorder->SetBrush(FSlateNoResource());
		CompassBorder->SetPadding(FMargin(0.0f));
	}
	if (CompassButton)
	{
		FButtonStyle Style =
		    Helper->BuildInkButtonStyle(false, NewState != EMurimControlState::Disabled, false, true, NewState);
		Style.SetNormalPadding(FMargin(6.0f));
		Style.SetPressedPadding(FMargin(6.0f, 7.0f, 6.0f, 5.0f));
		CompassButton->SetStyle(Style);
		CompassButton->SetIsEnabled(NewState != EMurimControlState::Disabled);
	}
}

#if !UE_BUILD_SHIPPING
void UMurimCompassWidget::SetPlaytestPreviewState(EMurimControlState State)
{
	ApplyCompassState(State);
}
#endif
