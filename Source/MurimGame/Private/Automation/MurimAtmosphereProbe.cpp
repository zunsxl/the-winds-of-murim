#include "MurimAtmosphereProbe.h"

#if !UE_BUILD_SHIPPING
#include "Components/DirectionalLightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/ScopeExit.h"
#include "TextureResource.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif

namespace MurimAtmosphereProbe
{
namespace
{
constexpr int32 Resolution = 256;
constexpr int32 CardPixels = 64;
constexpr int32 Offset = 48;
constexpr int32 SampleWidth = 16;
constexpr int32 SampleHeight = 8;
constexpr float Fov = 8.f;
constexpr float CardLux = 4.f;
const FVector Origin(-25900, 5500, 160);

// A west-facing card can be completely unlit on rainy Low. Give both faces the
// same diffuse illuminance along the whole lane, without lighting the fog or sky.
// Channel two is confined to this pair. The host is destroyed before the next view.
void LightCards(AActor& Host)
{
	auto* Key = NewObject<UDirectionalLightComponent>(&Host, NAME_None, RF_Transient);
	Key->SetMobility(EComponentMobility::Movable);
	Key->SetWorldRotation(FRotator::ZeroRotator);
	Key->SetLightingChannels(false, false, true);
	Key->SetCastShadows(false);
	Key->SetAtmosphereSunLight(false);
	Key->SetIndirectLightingIntensity(0.f);
	Key->SetVolumetricScatteringIntensity(0.f);
	Key->SetIntensity(CardLux);
	Key->RegisterComponent();
}

UStaticMeshComponent* MakeCard(AActor& Host, UStaticMesh& Cube, UMaterialInterface& Material, float Grey)
{
	auto* Matte = UMaterialInstanceDynamic::Create(&Material, &Host);
	Matte->SetVectorParameterValue(TEXT("Color"), FLinearColor(Grey, Grey, Grey));
	Matte->SetScalarParameterValue(TEXT("Roughness"), 1.f);
	auto* Card = NewObject<UStaticMeshComponent>(&Host, NAME_None, RF_Transient);
	Card->SetMobility(EComponentMobility::Movable);
	Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Card->SetLightingChannels(false, false, true);
	Card->SetCanEverAffectNavigation(false);
	Card->SetVisibleInSceneCaptureOnly(true);
	Card->bVisibleInRealTimeSkyCaptures = false;
	Card->bVisibleInReflectionCaptures = false;
	Card->SetCastShadow(false);
	Card->SetAffectDynamicIndirectLighting(false);
	Card->SetAffectDistanceFieldLighting(false);
	Card->SetStaticMesh(&Cube);
	Card->SetMaterial(0, Matte);
	Card->RegisterComponent();
	return Card;
}

// The 1 cm slab's front face lies exactly on the measured view-space depth plane.
void PlaceCard(UStaticMeshComponent& Card, double DepthCm, int32 PixelOffset)
{
	const double CmPerPixel = 2.0 * DepthCm * FMath::Tan(FMath::DegreesToRadians(Fov * 0.5)) / Resolution;
	const double Scale = CardPixels * CmPerPixel / 100.0;
	Card.SetWorldTransform(FTransform(FQuat::Identity, Origin + FVector(DepthCm + 0.5, PixelOffset * CmPerPixel, 0),
	                                  FVector(0.01, Scale, Scale)));
}

bool Sample(const TArray<FLinearColor>& Pixels, int32 CenterX, double DepthCm, double& MeanY, double& MeanDepth)
{
	MeanY = MeanDepth = 0;
	for (int32 Y = -SampleHeight / 2; Y < SampleHeight / 2; ++Y)
	{
		for (int32 X = -SampleWidth / 2; X < SampleWidth / 2; ++X)
		{
			const auto& Pixel = Pixels[(Resolution / 2 + Y) * Resolution + CenterX + X];
			// SceneCapturePixelShader writes linear scene depth in alpha. Reject any uncovered pixel,
			// including stale captures and occlusion. Allow for half-float rounding at long range.
			if (!FMath::IsFinite(Pixel.A) || FMath::Abs(Pixel.A - DepthCm) > FMath::Max(1.0, DepthCm * 0.002))
			{
				UE_LOG(LogTemp, Warning, TEXT("Air card at %.1f cm returned depth %.2f at %d,%d"), DepthCm, Pixel.A,
				       CenterX + X, Resolution / 2 + Y);
				return false;
			}
			MeanY += 0.2126 * Pixel.R + 0.7152 * Pixel.G + 0.0722 * Pixel.B;
			MeanDepth += Pixel.A;
		}
	}
	MeanY /= SampleWidth * SampleHeight;
	MeanDepth /= SampleWidth * SampleHeight;
	return FMath::IsFinite(MeanY);
}

bool ReadPair(USceneCaptureComponent2D& Camera, bool bFog, double DepthCm, FJsonObject& Row, double& Difference)
{
	Camera.ShowFlags.SetFog(bFog);
	Camera.CaptureScene();
	auto* Resource = Camera.TextureTarget->GameThread_GetRenderTargetResource();
	FReadSurfaceDataFlags Flags(RCM_MinMax);
	Flags.SetLinearToGamma(false);
	TArray<FLinearColor> Pixels;
	double Dark, Light, DarkDepth, LightDepth;
	if (!Resource || !Resource->ReadLinearColorPixels(Pixels, Flags) || Pixels.Num() != Resolution * Resolution ||
	    !Sample(Pixels, Resolution / 2 - Offset, DepthCm, Dark, DarkDepth) ||
	    !Sample(Pixels, Resolution / 2 + Offset, DepthCm, Light, LightDepth))
	{
		return false;
	}
	auto Pair = MakeShared<FJsonObject>();
	Pair->SetNumberField(TEXT("dark"), Dark);
	Pair->SetNumberField(TEXT("light"), Light);
	Pair->SetNumberField(TEXT("darkDepthCm"), DarkDepth);
	Pair->SetNumberField(TEXT("lightDepthCm"), LightDepth);
	Row.SetObjectField(bFog ? TEXT("on") : TEXT("off"), Pair);
	Difference = Light - Dark;
	if (!bFog && Difference <= 1.e-4)
	{
		UE_LOG(LogTemp, Warning, TEXT("Unresolved air cards at %.0f cm: dark %.6f, light %.6f"), DepthCm, Dark, Light);
	}
	return true;
}

USceneCaptureComponent2D* MakeCamera(AActor* Host)
{
	auto* Target = NewObject<UTextureRenderTarget2D>(Host, NAME_None, RF_Transient);
	Target->InitCustomFormat(Resolution, Resolution, PF_FloatRGBA, true);
	Target->UpdateResourceImmediate(true);
	auto* Camera = NewObject<USceneCaptureComponent2D>(Host, NAME_None, RF_Transient);
	Host->SetRootComponent(Camera);
	Camera->SetWorldLocationAndRotation(Origin, FRotator::ZeroRotator);
	Camera->FOVAngle = Fov;
	Camera->TextureTarget = Target;
	Camera->CaptureSource = SCS_SceneColorSceneDepth;
	Camera->bCaptureEveryFrame = false;
	Camera->bCaptureOnMovement = false;
	Camera->bAlwaysPersistRenderingState = false;
	Camera->bRenderInMainRenderer = false;
	Camera->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Camera->ShowFlags.SetPostProcessing(false);
	Camera->ShowFlags.SetSkyLighting(true);
	Camera->ShowFlags.SetAtmosphere(true);
	Camera->ShowFlags.SetVolumetricFog(true);
	Camera->ShowFlags.SetDynamicShadows(false);
	Camera->ShowFlags.SetSpecular(false);
	Camera->ShowFlags.SetPointLights(false);
	Camera->ShowFlags.SetSpotLights(false);
	Camera->ShowFlags.SetGlobalIllumination(false);
	Camera->ShowFlags.SetAmbientOcclusion(false);
	return Camera;
}

bool SampleLane(USceneCaptureComponent2D& Camera, UStaticMeshComponent& Dark, UStaticMeshComponent& Light,
                bool bPockets, TArray<TSharedPtr<FJsonValue>>& Rows, FString& Failure)
{
	for (int32 Repeat = 0; Repeat < 2; ++Repeat)
	{
		for (int32 Distance : {6, 35, 100, 253})
		{
			const double DepthCm = Distance * 100.0;
			PlaceCard(Dark, DepthCm, -Offset);
			PlaceCard(Light, DepthCm, Offset);
			auto Row = MakeShared<FJsonObject>();
			double Off = 0.0, On = 0.0;
			if (!ReadPair(Camera, false, DepthCm, *Row, Off) || !ReadPair(Camera, true, DepthCm, *Row, On) ||
			    Off <= 1.e-4)
			{
				Failure = FString::Printf(TEXT("air readback at %d m, contrast off %.6f, on %.6f"), Distance, Off, On);
				return false;
			}
			Row->SetNumberField(TEXT("distanceM"), Distance);
			Row->SetNumberField(TEXT("repeat"), Repeat);
			Row->SetBoolField(TEXT("pockets"), bPockets);
			Row->SetNumberField(TEXT("ratio"), On / Off);
			Rows.Add(MakeShared<FJsonValueObject>(Row));
		}
	}
	return true;
}
bool LoadCardAssets(UStaticMesh*& Cube, UMaterialInterface*& Material, FString& Failure)
{
	Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
#if WITH_EDITOR
	// The first LoadObject may return before the cube has render data. A component created
	// then has no scene proxy for the entire synchronous measurement, even after a readback.
	if (Cube && Cube->IsCompiling())
	{
		FStaticMeshCompilingManager::Get().FinishCompilation({Cube});
	}
#endif
	Material =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!Cube || !Cube->GetBoundingBox().GetSize().Equals(FVector(100.0), 0.01) || !Material)
	{
		Failure = TEXT("missing engine cube or matte material");
		return false;
	}
	// The default material would give both cards the same albedo.
	Material->EnsureIsComplete();
	return true;
}

bool PrepareLane(UWorld& World, TArray<ULocalFogVolumeComponent*>& Pockets,
                 TMap<UDirectionalLightComponent*, int32>& Priorities, FString& Failure)
{
	for (TActorIterator<AActor> It(&World); It; ++It)
	{
		// UE picks one forward directional light for volumetric fog, regardless of
		// lighting channels. Keep the city's original ordering ahead of the test key.
		if (auto* Light = It->FindComponentByClass<UDirectionalLightComponent>();
		    Light && Light->IsRegistered() && Light->IsVisible() && Light->ShouldRender())
		{
			const int32 Priority = Light->ForwardShadingPriority;
			if (Priority < MAX_int32)
			{
				Priorities.Add(Light, Priority);
				Light->SetForwardShadingPriority(Priority + 1);
			}
			if (Light->ForwardShadingPriority <= 0)
			{
				Failure = TEXT("cannot isolate the card light from city fog");
				return false;
			}
		}
		if (It->ActorHasTag(MurimSceneTags::LocalFog))
		{
			auto* Pocket = It->FindComponentByClass<ULocalFogVolumeComponent>();
			if (Pocket && Pocket->IsRegistered() && Pocket->IsVisible() && Pocket->ShouldRender())
			{
				Pockets.Add(Pocket);
			}
		}
	}
	if (Pockets.IsEmpty())
	{
		Failure = TEXT("no active Shuangjin local fog volumes to isolate");
		return false;
	}
	return true;
}

struct FCardRig
{
	AActor& Host;
	UStaticMesh& Cube;
	UMaterialInterface& Material;
};

bool ReadLane(const FCardRig& Rig, const TArray<ULocalFogVolumeComponent*>& Pockets,
              TArray<TSharedPtr<FJsonValue>>& Rows, FString& Failure)
{
	auto* Camera = MakeCamera(&Rig.Host);
	LightCards(Rig.Host);
	auto* Dark = MakeCard(Rig.Host, Rig.Cube, Rig.Material, 0.08f);
	auto* Light = MakeCard(Rig.Host, Rig.Cube, Rig.Material, 0.8f);
	if (!Dark->GetSceneProxy() || !Light->GetSceneProxy())
	{
		Failure = FString::Printf(TEXT("air cards missing render proxies, PSO pending %d/%d"),
		                          Dark->IsPSOPrecaching(), Light->IsPSOPrecaching());
		return false;
	}
	Camera->ShowOnlyComponent(Dark);
	Camera->ShowOnlyComponent(Light);
	Camera->RegisterComponent();
	// UE 5.8 FViewInfo::UpdatePreExposure leaves PreExposure at one for stateless scene captures.
	if (Camera->GetViewState(0))
	{
		Failure = TEXT("unexpected persistent exposure state");
		return false;
	}
	// One synchronous game tick holds sun, sky capture, weather and cloud phase. The show-only list
	// deliberately excludes city meshes and Niagara. Only the sensor's Fog flag varies within a pair.
	if (!SampleLane(*Camera, *Dark, *Light, true, Rows, Failure))
	{
		return false;
	}
	for (auto* Pocket : Pockets)
	{
		Pocket->SetVisibility(false);
	}
	if (!SampleLane(*Camera, *Dark, *Light, false, Rows, Failure))
	{
		return false;
	}
	return true;
}

void WriteMeasurement(FJsonObject& Record, int32 PocketCount, TArray<TSharedPtr<FJsonValue>>&& Rows)
{
	auto Number = [](double Value) { return MakeShared<FJsonValueNumber>(Value); };
	Record.SetNumberField(TEXT("preExposure"), 1);
	Record.SetNumberField(TEXT("cardKeyLux"), CardLux);
	Record.SetNumberField(TEXT("cardLightChannel"), 2);
	Record.SetStringField(TEXT("captureSource"), TEXT("SCS_SceneColorSceneDepth"));
	Record.SetArrayField(TEXT("resolution"), {Number(Resolution), Number(Resolution)});
	Record.SetArrayField(TEXT("cameraCm"), {Number(Origin.X), Number(Origin.Y), Number(Origin.Z)});
	Record.SetNumberField(TEXT("yawDeg"), 0);
	Record.SetNumberField(TEXT("pitchDeg"), 0);
	Record.SetNumberField(TEXT("fovDeg"), Fov);
	Record.SetNumberField(TEXT("cardPixels"), CardPixels);
	Record.SetArrayField(TEXT("samplePixels"), {Number(SampleWidth), Number(SampleHeight)});
	Record.SetNumberField(TEXT("pocketCount"), PocketCount);
	Record.SetArrayField(TEXT("rows"), MoveTemp(Rows));
}
} // namespace

bool Measure(UWorld& World, FJsonObject& Record, FString& Failure)
{
	UStaticMesh* Cube = nullptr;
	UMaterialInterface* Material = nullptr;
	if (!LoadCardAssets(Cube, Material, Failure))
	{
		return false;
	}
	FActorSpawnParameters Params;
	Params.ObjectFlags = RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto* Host = World.SpawnActor<AActor>(AActor::StaticClass(), Origin, FRotator::ZeroRotator, Params);
	if (!Host)
	{
		Failure = TEXT("cannot spawn temporary air probe");
		return false;
	}
	TArray<ULocalFogVolumeComponent*> Pockets;
	TMap<UDirectionalLightComponent*, int32> Priorities;
	ON_SCOPE_EXIT
	{
		for (const auto& Entry : Priorities)
		{
			Entry.Key->SetForwardShadingPriority(Entry.Value);
		}
		for (auto* Pocket : Pockets)
		{
			Pocket->SetVisibility(true);
		}
		Host->Destroy();
	};
	TArray<TSharedPtr<FJsonValue>> Rows;
	if (!PrepareLane(World, Pockets, Priorities, Failure) ||
	    !ReadLane({*Host, *Cube, *Material}, Pockets, Rows, Failure))
	{
		return false;
	}
	WriteMeasurement(Record, Pockets.Num(), MoveTemp(Rows));
	return true;
}
} // namespace MurimAtmosphereProbe
#endif
