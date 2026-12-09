#include "UI/MurimCursorWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Engine/World.h"
#include "UI/MurimUIStyleHelper.h"

UMurimCursorWidget::UMurimCursorWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UMurimCursorWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FVector2D SizePx = Helper->GetTheme().CursorSizePx;

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CursorSizer"));
	Sizer->SetWidthOverride(static_cast<float>(SizePx.X));
	Sizer->SetHeightOverride(static_cast<float>(SizePx.Y));
	WidgetTree->RootWidget = Sizer;

	CursorImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CursorImage"));
	CursorImage->SetVisibility(ESlateVisibility::HitTestInvisible);
	Sizer->AddChild(CursorImage);
}

void UMurimCursorWidget::ApplyThemeStyles()
{
	SetCursorState(CurrentCursorState);
}

void UMurimCursorWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (!CachedPC.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			CachedPC = Cast<AMurimPlayerController>(World->GetFirstPlayerController());
		}
	}
	if (AMurimPlayerController* PC = CachedPC.Get())
	{
		if (!DragStateHandle.IsValid())
		{
			DragStateHandle =
			    PC->OnCameraDragStateChanged().AddUObject(this, &UMurimCursorWidget::HandleCameraDragChanged);
		}
		SetCursorState(PC->IsCameraDragActive() ? EMurimCursorVisualState::CameraDrag
		                                        : EMurimCursorVisualState::Default);
	}
}

void UMurimCursorWidget::NativeDestruct()
{
	if (AMurimPlayerController* PC = CachedPC.Get())
	{
		PC->OnCameraDragStateChanged().Remove(DragStateHandle);
	}
	DragStateHandle.Reset();
	Super::NativeDestruct();
}

void UMurimCursorWidget::BindToPlayerController(AMurimPlayerController* InPC)
{
	if (AMurimPlayerController* OldPC = CachedPC.Get())
	{
		OldPC->OnCameraDragStateChanged().Remove(DragStateHandle);
		DragStateHandle.Reset();
	}
	CachedPC = InPC;
	if (InPC)
	{
		DragStateHandle =
		    InPC->OnCameraDragStateChanged().AddUObject(this, &UMurimCursorWidget::HandleCameraDragChanged);
		SetCursorState(InPC->IsCameraDragActive() ? EMurimCursorVisualState::CameraDrag
		                                          : EMurimCursorVisualState::Default);
	}
}

void UMurimCursorWidget::SetCursorState(EMurimCursorVisualState NewState)
{
	CurrentCursorState = NewState;
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	const FString& Path =
	    (NewState == EMurimCursorVisualState::CameraDrag) ? Theme.CursorCameraDragPath : Theme.CursorDefaultPath;
	const FVector2D Hotspot = GetCurrentHotspotNormalized();
	const FLinearColor Tint =
	    (NewState == EMurimCursorVisualState::CameraDrag) ? Theme.BronzeGoldHighlight : Theme.BrightIvoryHighlight;

	if (CursorImage)
	{
		CursorImage->SetBrush(Helper->MakeImageBrush(Path, Theme.CursorSizePx, Tint));
		CursorImage->SetRenderTranslation(
		    FVector2D(-Hotspot.X * Theme.CursorSizePx.X, -Hotspot.Y * Theme.CursorSizePx.Y));
	}
}

namespace
{
const FMurimUIThemeConfig& ResolveThemeOrDefault(const UMurimUIStyleHelper* Helper)
{
	if (Helper)
	{
		return Helper->GetTheme();
	}
	static const FMurimUIThemeConfig DefaultTheme;
	return DefaultTheme;
}
} // namespace

FVector2D UMurimCursorWidget::GetCurrentHotspotNormalized() const
{
	const FMurimUIThemeConfig& Theme = ResolveThemeOrDefault(StyleHelper);
	return (CurrentCursorState == EMurimCursorVisualState::CameraDrag) ? Theme.CursorCameraDragHotspot
	                                                                   : Theme.CursorDefaultHotspot;
}

FString UMurimCursorWidget::GetCurrentTexturePath() const
{
	const FMurimUIThemeConfig& Theme = ResolveThemeOrDefault(StyleHelper);
	return (CurrentCursorState == EMurimCursorVisualState::CameraDrag) ? Theme.CursorCameraDragPath
	                                                                   : Theme.CursorDefaultPath;
}

void UMurimCursorWidget::HandleCameraDragChanged(bool bDragActive)
{
	SetCursorState(bDragActive ? EMurimCursorVisualState::CameraDrag : EMurimCursorVisualState::Default);
}
