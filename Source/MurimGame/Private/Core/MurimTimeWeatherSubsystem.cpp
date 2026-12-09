#include "Core/MurimTimeWeatherSubsystem.h"
#include "Camera/MurimCameraRig.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"

namespace
{
struct FTimePhaseWeights
{
	float SunUp = 0.0f;
	float Day = 0.0f;
	float Twilight = 0.0f;
	float Dawn = 0.0f;
	float Dusk = 0.0f;
	float Night = 0.0f;
};

struct FFogTargetParams
{
	float Density = 0.0035f;
	float StartDistance = 14000.0f;
	float MaxOpacity = 0.45f;
	FLinearColor Color = FLinearColor(0.68f, 0.77f, 0.88f, 1.0f);
};

FLinearColor ToLinearColor(const FMurimVec3& V)
{
	return FLinearColor(static_cast<float>(V.X), static_cast<float>(V.Y), static_cast<float>(V.Z), 0.0f);
}

float ComputeMistOnlyRate(const FMurimMpcParameterSnapshot& Mpc)
{
	return (Mpc.RainIntensity < 0.15f && Mpc.SnowIntensity < 0.15f) ? Mpc.MistDensity : 0.0f;
}

float ComputeSpringPetalsRate(const FMurimMpcParameterSnapshot& Mpc)
{
	const bool bDry = (Mpc.RainIntensity < 0.15f && Mpc.SnowIntensity < 0.15f);
	return bDry ? FMath::Clamp((Mpc.SpringBlossomWeight - 0.20f) * 1.25f, 0.0f, 1.0f) : 0.0f;
}

float ComputeWindGustsRate(const FMurimMpcParameterSnapshot& Mpc)
{
	const bool bDry = (Mpc.RainIntensity < 0.20f && Mpc.SnowIntensity < 0.20f);
	return bDry ? FMath::Clamp((Mpc.WindStrength - 0.18f) * 1.4f, 0.0f, 1.0f) : 0.0f;
}

float ComputeFirefliesRate(const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	const bool bDryWarm = (Mpc.RainIntensity < 0.10f && Mpc.SnowIntensity < 0.10f && Mpc.SnowCover < 0.15f);
	return bDryWarm ? FMath::Clamp(W.Dusk * 0.85f + W.Night, 0.0f, 1.0f) : 0.0f;
}

void SetMpcScalarIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName, float NewVal,
                           float& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetScalarParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

void SetMpcVectorIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName,
                           const FLinearColor& NewVal, FLinearColor& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetVectorParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

FTimePhaseWeights ComputeTimePhaseWeights(float Time01)
{
	FTimePhaseWeights W;
	// Align strictly with ClockConfig boundaries: Dawn [500,700), Day [700,1800), Dusk [1800,2000), Night [2000,2400) U
	// [0,500).
	const float DawnRise = FMath::SmoothStep(0.2083333f, 0.2583333f, Time01);
	const float DuskFall = 1.0f - FMath::SmoothStep(0.7833333f, 0.8333333f, Time01);
	W.SunUp = DawnRise * DuskFall;
	W.Night = 1.0f - W.SunUp;

	const float MorningToDay = FMath::SmoothStep(0.28f, 0.34f, Time01);
	const float DayToEvening = 1.0f - FMath::SmoothStep(0.68f, 0.75f, Time01);
	W.Day = MorningToDay * DayToEvening;
	W.Twilight = FMath::Max(0.0f, W.SunUp - W.Day);
	W.Dawn = (Time01 < 0.5f) ? W.Twilight : 0.0f;
	W.Dusk = (Time01 >= 0.5f) ? W.Twilight : 0.0f;
	return W;
}

struct FWeatherBlendWeights
{
	float OvercastAlpha = 0.0f;
	float EffectiveLightAlpha = 0.0f;
	float PlainOvercastBlend = 1.0f;
	float RainBlend = 0.0f;
	float SnowBlend = 0.0f;
};

FWeatherBlendWeights ComputeWeatherBlendWeights(const FMurimMpcParameterSnapshot& Mpc)
{
	FWeatherBlendWeights Out;
	Out.OvercastAlpha = FMath::Clamp((Mpc.CloudCoverage - 0.15f) / 0.85f, 0.0f, 1.0f);
	const float RainW = FMath::Clamp(Mpc.RainIntensity, 0.0f, 1.0f);
	const float SnowW = FMath::Clamp(Mpc.SnowIntensity, 0.0f, 1.0f);
	const float PrecipSum = RainW + SnowW;
	Out.RainBlend = (PrecipSum > 1.0f) ? (RainW / PrecipSum) : RainW;
	Out.SnowBlend = (PrecipSum > 1.0f) ? (SnowW / PrecipSum) : SnowW;
	Out.PlainOvercastBlend = FMath::Max(0.0f, 1.0f - Out.RainBlend - Out.SnowBlend);
	Out.EffectiveLightAlpha = FMath::Max(Out.OvercastAlpha, FMath::Clamp(PrecipSum, 0.0f, 1.0f));
	return Out;
}

struct FDirLightDriveParams
{
	float MinUpZ = -1.0f;
	float MaxUpZ = 1.0f;
	float Intensity = 0.0f;
	FLinearColor Color = FLinearColor::White;
	bool bAllowAtmosphereSunLight = false;
};

void ClampDirectionZ(FVector& SourceDir, float TargetZ)
{
	const double ClampedZ = FMath::Clamp(static_cast<double>(TargetZ), -0.99, 0.99);
	const double HorizLen = FMath::Sqrt(SourceDir.X * SourceDir.X + SourceDir.Y * SourceDir.Y);
	const double TargetHorizLen = FMath::Sqrt(1.0 - ClampedZ * ClampedZ);
	if (HorizLen > UE_SMALL_NUMBER)
	{
		const double Scale = TargetHorizLen / HorizLen;
		SourceDir.X *= Scale;
		SourceDir.Y *= Scale;
	}
	else
	{
		SourceDir.X = TargetHorizLen;
		SourceDir.Y = 0.0;
	}
	SourceDir.Z = ClampedZ;
}

void ApplyDirectionalLight(ADirectionalLight* Light, const FMurimVec3& RawDir, const FDirLightDriveParams& Params)
{
	if (!Light)
	{
		return;
	}
	FVector SourceDir(static_cast<float>(RawDir.X), static_cast<float>(RawDir.Y), static_cast<float>(RawDir.Z));
	SourceDir = SourceDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	if (Params.MinUpZ > -0.99f && SourceDir.Z < Params.MinUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MinUpZ);
	}
	if (Params.MaxUpZ < 0.99f && SourceDir.Z > Params.MaxUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MaxUpZ);
	}
	Light->SetActorRotation((-SourceDir).Rotation());

	if (ULightComponent* LightComp = Light->GetLightComponent())
	{
		const bool bActive = Params.Intensity > 0.01f;
		LightComp->SetIntensity(bActive ? Params.Intensity : 0.0f);
		LightComp->SetLightColor(Params.Color);
		LightComp->SetVisibility(bActive);
		LightComp->SetCastShadows(bActive);
		if (UDirectionalLightComponent* DirComp = Cast<UDirectionalLightComponent>(LightComp))
		{
			DirComp->SetAtmosphereSunLight(bActive && Params.bAllowAtmosphereSunLight);
		}
	}
}

FFogTargetParams ComputeFogParams(const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	const FLinearColor DayFogCol(0.72f, 0.80f, 0.90f, 1.0f);
	const FLinearColor DawnFogCol(0.86f, 0.72f, 0.62f, 1.0f);
	const FLinearColor DuskFogCol(0.82f, 0.64f, 0.54f, 1.0f);
	const FLinearColor NightFogCol(0.05f, 0.08f, 0.18f, 1.0f);

	FFogTargetParams ClearFog;
	ClearFog.Density = 0.0028f * W.Day + 0.0040f * W.Twilight + 0.0042f * W.Night;
	ClearFog.StartDistance = 18000.0f;
	ClearFog.MaxOpacity = 0.42f * W.Day + 0.48f * W.Twilight + 0.48f * W.Night;
	ClearFog.Color = DayFogCol * W.Day + DawnFogCol * W.Dawn + DuskFogCol * W.Dusk + NightFogCol * W.Night;

	const float RainW = FMath::Clamp(Mpc.RainIntensity, 0.0f, 1.0f);
	const float SnowW = FMath::Clamp(Mpc.SnowIntensity, 0.0f, 1.0f);
	const float PrecipW = FMath::Clamp(RainW + SnowW, 0.0f, 1.0f);
	const float MistW = FMath::Clamp((Mpc.MistDensity - 0.10f) / 0.75f, 0.0f, 1.0f) * (1.0f - PrecipW);
	const float WeatherSum = MistW + RainW + SnowW;
	if (WeatherSum <= 0.001f)
	{
		return ClearFog;
	}

	const float MistDensityVal = 0.0068f + 0.0032f * FMath::Clamp(Mpc.MistDensity, 0.0f, 1.0f);
	const float RainDensityVal = 0.009f + 0.008f * RainW;
	const float SnowDensityVal = 0.010f + 0.008f * SnowW;

	const float InvSum = 1.0f / WeatherSum;
	FFogTargetParams WeatherFog;
	WeatherFog.Density = (MistW * MistDensityVal + RainW * RainDensityVal + SnowW * SnowDensityVal) * InvSum;
	WeatherFog.StartDistance = (MistW * 10000.0f + RainW * 18000.0f + SnowW * 18000.0f) * InvSum;
	WeatherFog.MaxOpacity = (MistW * 0.54f + RainW * 0.52f + SnowW * 0.54f) * InvSum;

	const FLinearColor MistCol(0.68f, 0.78f, 0.90f, 1.0f);
	const FLinearColor RainCol(0.62f, 0.70f, 0.80f, 1.0f);
	const FLinearColor SnowCol(0.84f, 0.89f, 0.96f, 1.0f);
	const FLinearColor BaseWeatherCol = (MistCol * MistW + RainCol * RainW + SnowCol * SnowW) * InvSum;
	WeatherFog.Color = FMath::Lerp(BaseWeatherCol, NightFogCol, 0.80f * W.Night);

	const float BlendAlpha = FMath::Clamp(WeatherSum, 0.0f, 1.0f);
	FFogTargetParams Out;
	Out.Density = FMath::Lerp(ClearFog.Density, WeatherFog.Density, BlendAlpha);
	Out.StartDistance = FMath::Lerp(ClearFog.StartDistance, WeatherFog.StartDistance, BlendAlpha);
	Out.MaxOpacity = FMath::Lerp(ClearFog.MaxOpacity, WeatherFog.MaxOpacity, BlendAlpha);
	Out.Color = FMath::Lerp(ClearFog.Color, WeatherFog.Color, BlendAlpha);
	return Out;
}

void DriveCelestialLights(ADirectionalLight* SunLight, ADirectionalLight* MoonLight,
                          const FMurimWorldEnvironmentSnapshot& Snapshot, const FTimePhaseWeights& W,
                          const FWeatherBlendWeights& WB)
{
	const FLinearColor DayColor(1.00f, 0.96f, 0.89f, 1.0f);
	const FLinearColor DawnColor(1.00f, 0.80f, 0.58f, 1.0f);
	const FLinearColor DuskColor(1.00f, 0.72f, 0.46f, 1.0f);
	const FLinearColor ClearSunColor =
	    (W.SunUp > 0.001f) ? (DayColor * W.Day + DawnColor * W.Dawn + DuskColor * W.Dusk) * (1.0f / W.SunUp) : DayColor;
	const float ClearSunIntensity = 8.2f * W.Day + 5.6f * W.Dawn + 5.4f * W.Dusk;

	const FLinearColor OvercastSunColor = FLinearColor(0.82f, 0.89f, 0.98f, 1.0f) * WB.PlainOvercastBlend +
	                                      FLinearColor(0.84f, 0.89f, 0.96f, 1.0f) * WB.RainBlend +
	                                      FLinearColor(0.94f, 0.97f, 1.00f, 1.0f) * WB.SnowBlend;
	const float OvercastSunIntensity =
	    (1.50f * WB.PlainOvercastBlend + 2.6f * WB.RainBlend + 4.2f * WB.SnowBlend) * W.SunUp;

	FDirLightDriveParams SunParams;
	SunParams.Color = FMath::Lerp(ClearSunColor, OvercastSunColor, WB.EffectiveLightAlpha);
	SunParams.Intensity = FMath::Lerp(ClearSunIntensity, OvercastSunIntensity, WB.EffectiveLightAlpha);
	if (W.SunUp > 0.001f)
	{
		SunParams.MinUpZ = 0.26f * FMath::SmoothStep(0.0f, 0.20f, W.SunUp);
		SunParams.MaxUpZ = 1.0f;
		SunParams.bAllowAtmosphereSunLight = (SunParams.Intensity > 0.01f);
	}
	else
	{
		// Drop SunLight cleanly below horizon (Pitch >= +12.7 deg) and disable SkyAtmosphere scattering at Night.
		SunParams.MinUpZ = -1.0f;
		SunParams.MaxUpZ = -0.22f;
		SunParams.Intensity = 0.0f;
		SunParams.bAllowAtmosphereSunLight = false;
	}
	ApplyDirectionalLight(SunLight, Snapshot.SunDirection, SunParams);

	const float MoonWeatherScale = FMath::Lerp(1.0f, 0.50f, WB.EffectiveLightAlpha);
	FDirLightDriveParams MoonParams;
	MoonParams.Color = FLinearColor(0.70f, 0.82f, 1.00f, 1.0f);
	MoonParams.Intensity = 1.15f * W.Night * MoonWeatherScale;
	MoonParams.MinUpZ = (W.Night > 0.001f) ? 0.43f : -1.0f; // >= 25.4 deg elevation at Night
	MoonParams.MaxUpZ = 1.0f;
	MoonParams.bAllowAtmosphereSunLight = false; // MoonLight must never trigger daytime SkyAtmosphere scattering.
	ApplyDirectionalLight(MoonLight, Snapshot.MoonDirection, MoonParams);
}

void DriveSkyLightAndFog(ASkyLight* SkyLightActor, AExponentialHeightFog* FogActor, const FTimePhaseWeights& W,
                         const FWeatherBlendWeights& WB, const FMurimMpcParameterSnapshot& Mpc)
{
	if (SkyLightActor)
	{
		if (USkyLightComponent* SkyComp = SkyLightActor->GetLightComponent())
		{
			const float ClearSkyInt = 1.22f * W.Day + 1.25f * W.Dawn + 1.15f * W.Dusk + 0.22f * W.Night;
			const FLinearColor ClearSkyCol =
			    FLinearColor(0.78f, 0.86f, 0.98f, 1.0f) * W.Day + FLinearColor(0.62f, 0.74f, 0.96f, 1.0f) * W.Dawn +
			    FLinearColor(0.56f, 0.68f, 0.94f, 1.0f) * W.Dusk + FLinearColor(0.28f, 0.38f, 0.62f, 1.0f) * W.Night;

			const float DayOvercastInt = 1.55f * WB.PlainOvercastBlend + 1.30f * WB.RainBlend + 1.50f * WB.SnowBlend;
			const FLinearColor DayOvercastCol = FLinearColor(0.76f, 0.84f, 0.94f, 1.0f) * WB.PlainOvercastBlend +
			                                    FLinearColor(0.70f, 0.78f, 0.88f, 1.0f) * WB.RainBlend +
			                                    FLinearColor(0.86f, 0.91f, 0.98f, 1.0f) * WB.SnowBlend;

			const float OvercastSkyInt = FMath::Lerp(DayOvercastInt, 0.18f, W.Night);
			const FLinearColor OvercastSkyCol =
			    FMath::Lerp(DayOvercastCol, FLinearColor(0.24f, 0.33f, 0.54f, 1.0f), W.Night);

			SkyComp->SetIntensity(FMath::Lerp(ClearSkyInt, OvercastSkyInt, WB.EffectiveLightAlpha));
			SkyComp->SetLightColor(FMath::Lerp(ClearSkyCol, OvercastSkyCol, WB.EffectiveLightAlpha));
		}
	}

	if (FogActor)
	{
		if (UExponentialHeightFogComponent* FogComp = FogActor->GetComponent())
		{
			const FFogTargetParams Fog = ComputeFogParams(W, Mpc);
			FogComp->SetFogDensity(Fog.Density);
			FogComp->SetStartDistance(Fog.StartDistance);
			FogComp->SetFogMaxOpacity(Fog.MaxOpacity);
			FogComp->SetFogInscatteringColor(Fog.Color);

			const float VolExtinction =
			    FMath::Lerp(0.62f, 1.65f, FMath::Clamp(Mpc.MistDensity, 0.0f, 1.0f)) *
			    FMath::Lerp(1.0f, 1.20f, W.Twilight) * FMath::Lerp(1.0f, 0.72f, W.Night);
			FogComp->SetVolumetricFogExtinctionScale(VolExtinction);
			FogComp->SetVolumetricFogAlbedo(Fog.Color.ToFColor(true));
		}
	}
}

void DriveLocalFogVolumes(const TArray<TWeakObjectPtr<ULocalFogVolumeComponent>>& LocalFogs,
                          const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	if (LocalFogs.IsEmpty())
	{
		return;
	}
	const float MistDrive = FMath::Clamp(Mpc.MistDensity, 0.05f, 1.0f);
	const float PhaseBoost = 1.0f + 0.55f * W.Dawn + 0.45f * W.Dusk;
	const float RadialExt = FMath::Lerp(0.0018f, 0.0115f, MistDrive) * PhaseBoost * FMath::Lerp(1.0f, 0.55f, W.Night);
	const float HeightExt = RadialExt * 0.50f;
	const FLinearColor Albedo =
	    FLinearColor(0.76f, 0.84f, 0.92f, 1.0f) * W.Day + FLinearColor(0.92f, 0.78f, 0.66f, 1.0f) * W.Dawn +
	    FLinearColor(0.88f, 0.70f, 0.58f, 1.0f) * W.Dusk + FLinearColor(0.18f, 0.26f, 0.42f, 1.0f) * W.Night;

	for (const TWeakObjectPtr<ULocalFogVolumeComponent>& WeakComp : LocalFogs)
	{
		if (ULocalFogVolumeComponent* Comp = WeakComp.Get())
		{
			Comp->RadialFogExtinction = RadialExt;
			Comp->HeightFogExtinction = HeightExt;
			Comp->FogAlbedo = Albedo;
			Comp->MarkRenderStateDirty();
		}
	}
}
} // namespace

bool UMurimTimeWeatherSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World != nullptr && World->IsGameWorld();
}

void UMurimTimeWeatherSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	UMurimConfigFileLoader::LoadClockConfig(ClockConfig);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherConfig);
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;

	ClockModel.Configure(ClockConfig);
	WeatherModel.Configure(WeatherConfig, ActiveWorldSeed);

	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(MurimAssetPaths::MpcWorldState));
	if (FPackageName::DoesPackageExist(PackageName))
	{
		CachedMpcAsset = LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcWorldState);
	}

	FocusDeactivatedHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
	    this, &UMurimTimeWeatherSubsystem::HandleApplicationDeactivated);

	EnterTitleScreen();
}

void UMurimTimeWeatherSubsystem::Deinitialize()
{
	FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(FocusDeactivatedHandle);
	FocusDeactivatedHandle.Reset();

	CachedMpcInstance = nullptr;
	CachedMpcAsset = nullptr;
	bHasPushedMpcSnapshot = false;
	CachedSunLight.Reset();
	CachedMoonLight.Reset();
	CachedSkyLight.Reset();
	CachedHeightFog.Reset();
	CachedCameraRig.Reset();
	CachedValleyMistVfx.Reset();
	CachedRainVfx.Reset();
	CachedSnowVfx.Reset();
	CachedAutumnLeavesVfx.Reset();
	CachedSpringPetalsVfx.Reset();
	CachedWindGustsVfx.Reset();
	CachedFirefliesVfx.Reset();
	CachedLocalFogVolumes.Reset();

	Super::Deinitialize();
}

void UMurimTimeWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ResolveWorldBindings();
	RefreshSnapshotsAndOutputs();
}

void UMurimTimeWeatherSubsystem::ResolveWorldBindings()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (CachedMpcAsset)
	{
		CachedMpcInstance = World->GetParameterCollectionInstance(CachedMpcAsset);
		bHasPushedMpcSnapshot = false;
	}
	CachedLocalFogVolumes.Reset();

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		BindWorldActor(*It);
	}

	if (!CachedCameraRig.IsValid())
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			CachedCameraRig = GM->GetCameraRig();
		}
	}
}

void UMurimTimeWeatherSubsystem::BindWorldActor(AActor* Actor)
{
	if (!Actor)
	{
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::SunLight)) { CachedSunLight = Cast<ADirectionalLight>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::MoonLight)) { CachedMoonLight = Cast<ADirectionalLight>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::HeightFog)) { CachedHeightFog = Cast<AExponentialHeightFog>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return;
	}
	if (ASkyLight* SkyLight = Cast<ASkyLight>(Actor)) { CachedSkyLight = SkyLight; return; }
	if (AMurimCameraRig* Rig = Cast<AMurimCameraRig>(Actor)) { CachedCameraRig = Rig; return; }

	struct FVfxTagBinding { const FName* Tag; TWeakObjectPtr<UNiagaraComponent>* Target; };
	const FVfxTagBinding VfxBindings[] = {
	    {&MurimSceneTags::ValleyMistVfx, &CachedValleyMistVfx},
	    {&MurimSceneTags::RainVfx, &CachedRainVfx},
	    {&MurimSceneTags::SnowVfx, &CachedSnowVfx},
	    {&MurimSceneTags::AutumnLeavesVfx, &CachedAutumnLeavesVfx},
	    {&MurimSceneTags::SpringPetalsVfx, &CachedSpringPetalsVfx},
	    {&MurimSceneTags::WindGustsVfx, &CachedWindGustsVfx},
	    {&MurimSceneTags::FirefliesVfx, &CachedFirefliesVfx},
	};
	for (const FVfxTagBinding& Entry : VfxBindings)
	{
		if (Actor->ActorHasTag(*Entry.Tag))
		{
			*Entry.Target = Actor->FindComponentByClass<UNiagaraComponent>();
			return;
		}
	}
}

void UMurimTimeWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bTitleScreenMode)
	{
		return;
	}

	const uint64 TicksAdvanced = ClockModel.Step(static_cast<double>(DeltaTime));
	WeatherModel.Update(ClockModel, TicksAdvanced);
	RefreshSnapshotsAndOutputs();

	if (TicksAdvanced > 0)
	{
		TimeWeatherChangedDelegate.Broadcast();
	}
}

TStatId UMurimTimeWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimTimeWeatherSubsystem, STATGROUP_Tickables);
}

void UMurimTimeWeatherSubsystem::EnterTitleScreen()
{
	bTitleScreenMode = true;
	bMenuOpen = false;
	bPausedBeforeMenu = false;
	ClockModel.ConfigureForTitleScreen();
	WeatherModel.ConfigureForTitleScreen(ClockModel);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::StartNewSession(uint64 WorldSeedOverride)
{
	bTitleScreenMode = false;
	bMenuOpen = false;
	bPausedBeforeMenu = false;

	if (WorldSeedOverride != 0ULL)
	{
		ActiveWorldSeed = WorldSeedOverride;
	}
	else if (bHasForcedSeed)
	{
		ActiveWorldSeed = ForcedSeedValue;
	}
	else
	{
		ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
	}

	ClockModel.ResetToSessionStart();
	WeatherModel.ResetToSessionStart(ActiveWorldSeed);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::TogglePause()
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.TogglePause();
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetPaused(bool bInPaused)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetPaused(bInPaused);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetSpeed(EMurimClockSpeed NewSpeed)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetSpeed(NewSpeed);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::PauseForSystemMenu()
{
	if (bTitleScreenMode || bMenuOpen)
	{
		return;
	}
	bPausedBeforeMenu = ClockModel.IsPaused();
	bMenuOpen = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::RestoreFromSystemMenu()
{
	if (!bMenuOpen)
	{
		return;
	}
	bMenuOpen = false;
	if (!bTitleScreenMode)
	{
		ClockModel.SetPaused(bPausedBeforeMenu);
		WeatherModel.Update(ClockModel, 0);
		RefreshSnapshotsAndOutputs();
		TimeWeatherChangedDelegate.Broadcast();
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationFocusLost()
{
	if (bTitleScreenMode)
	{
		return;
	}
	bPausedBeforeMenu = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::SetForcedSeed(uint64 InForcedSeed)
{
	bHasForcedSeed = true;
	ForcedSeedValue = InForcedSeed;
	ActiveWorldSeed = InForcedSeed;
}

void UMurimTimeWeatherSubsystem::ClearForcedSeed()
{
	bHasForcedSeed = false;
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
}

void UMurimTimeWeatherSubsystem::AdvanceTimeTicks(uint64 TicksToAdvance)
{
	const bool bWasPaused = ClockModel.IsPaused();
	if (bWasPaused || TicksToAdvance == 0)
	{
		return;
	}
	const double StepSec =
	    ClockConfig.BaseTickSeconds / static_cast<double>(FMath::Max(1, ClockModel.GetSpeedMultiplier()));
	for (uint64 Idx = 0; Idx < TicksToAdvance; ++Idx)
	{
		const uint64 Stepped = ClockModel.Step(StepSec);
		WeatherModel.Update(ClockModel, Stepped);
	}
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceClockState(int32 Year, EMurimSeason Season, int32 DayOfSeason, int32 TickInDay)
{
	FMurimClockConfig OverrideCfg = ClockConfig;
	OverrideCfg.InitialYear = FMath::Clamp(Year, 1, 9999);
	OverrideCfg.InitialSeasonIndex = static_cast<int32>(Season);
	OverrideCfg.InitialDayOfSeason = FMath::Clamp(DayOfSeason, 1, ClockConfig.DaysPerSeason);
	OverrideCfg.InitialTickInDay = FMath::Clamp(TickInDay, 0, ClockConfig.TicksPerGameDay - 1);

	const bool bKeepPaused = ClockModel.IsPaused();
	const EMurimClockSpeed KeepSpeed = ClockModel.GetLastActiveSpeed();
	ClockModel.Configure(OverrideCfg);
	ClockModel.SetSpeed(KeepSpeed);
	ClockModel.SetPaused(bKeepPaused);
	WeatherModel.SyncAfterClockOverride(ClockModel);
	RefreshSnapshotsAndOutputs();
	DeactivateInactiveWeatherVfx();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceWeather(EMurimWeatherState TargetState, bool bImmediate)
{
	if (bImmediate)
	{
		WeatherModel.ForceWeatherImmediate(TargetState);
		WeatherModel.SyncAfterClockOverride(ClockModel);
	}
	else
	{
		WeatherModel.ForceWeatherTransition(TargetState);
		WeatherModel.Update(ClockModel, 0);
	}
	RefreshSnapshotsAndOutputs();
	if (bImmediate)
	{
		DeactivateInactiveWeatherVfx();
	}
	TimeWeatherChangedDelegate.Broadcast();
}
#endif

void UMurimTimeWeatherSubsystem::RefreshSnapshotsAndOutputs()
{
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	UpdateLightingAndVfx();
}

void UMurimTimeWeatherSubsystem::BuildMpcSnapshot()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	CachedMpcSnapshot.TimeOfDay01 = static_cast<float>(S.TimeOfDay01);
	CachedMpcSnapshot.SeasonIndex = static_cast<float>(S.SeasonIndex);
	CachedMpcSnapshot.SeasonProgress = static_cast<float>(S.SeasonProgress);
	CachedMpcSnapshot.Wetness = static_cast<float>(S.Wetness);
	CachedMpcSnapshot.SnowCover = static_cast<float>(S.SnowCover);
	CachedMpcSnapshot.FrostLevel = static_cast<float>(S.FrostLevel);
	CachedMpcSnapshot.MistDensity = static_cast<float>(S.MistDensity);
	CachedMpcSnapshot.CloudCoverage = static_cast<float>(S.CloudCoverage);
	CachedMpcSnapshot.WindStrength = static_cast<float>(S.WindStrength);
	CachedMpcSnapshot.WindTime = static_cast<float>(S.WindTime);
	CachedMpcSnapshot.DeciduousBareness = static_cast<float>(S.DeciduousBareness);
	CachedMpcSnapshot.SpringBlossomWeight = static_cast<float>(S.SpringBlossomWeight);
	CachedMpcSnapshot.RainIntensity = static_cast<float>(S.RainIntensity);
	CachedMpcSnapshot.SnowIntensity = static_cast<float>(S.SnowIntensity);
	CachedMpcSnapshot.AutumnLeafFallActive = static_cast<float>(S.AutumnLeafFallActive);
	CachedMpcSnapshot.SimulationPaused = S.bSimulationPaused ? 1.0f : 0.0f;

	CachedMpcSnapshot.WindDirection =
	    FLinearColor(static_cast<float>(S.WindDirection.X), static_cast<float>(S.WindDirection.Y), 0.0f, 0.0f);
	CachedMpcSnapshot.SunDirection = ToLinearColor(S.SunDirection);
	CachedMpcSnapshot.MoonDirection = ToLinearColor(S.MoonDirection);
	CachedMpcSnapshot.SeasonalFoliageTint = FLinearColor(S.SeasonalFoliageTint.R, S.SeasonalFoliageTint.G,
	                                                     S.SeasonalFoliageTint.B, S.SeasonalFoliageTint.A);
}

void UMurimTimeWeatherSubsystem::PushSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedMpcInstance;
	if (!Mpc)
	{
		return;
	}

	const bool bForce = !bHasPushedMpcSnapshot;
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::TimeOfDay01, CachedMpcSnapshot.TimeOfDay01,
	                      LastPushedMpcSnapshot.TimeOfDay01, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SeasonIndex, CachedMpcSnapshot.SeasonIndex,
	                      LastPushedMpcSnapshot.SeasonIndex, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SeasonProgress, CachedMpcSnapshot.SeasonProgress,
	                      LastPushedMpcSnapshot.SeasonProgress, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::Wetness, CachedMpcSnapshot.Wetness, LastPushedMpcSnapshot.Wetness,
	                      bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SnowCover, CachedMpcSnapshot.SnowCover, LastPushedMpcSnapshot.SnowCover,
	                      bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::FrostLevel, CachedMpcSnapshot.FrostLevel,
	                      LastPushedMpcSnapshot.FrostLevel, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::MistDensity, CachedMpcSnapshot.MistDensity,
	                      LastPushedMpcSnapshot.MistDensity, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::CloudCoverage, CachedMpcSnapshot.CloudCoverage,
	                      LastPushedMpcSnapshot.CloudCoverage, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::WindStrength, CachedMpcSnapshot.WindStrength,
	                      LastPushedMpcSnapshot.WindStrength, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::WindTime, CachedMpcSnapshot.WindTime, LastPushedMpcSnapshot.WindTime,
	                      bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::DeciduousBareness, CachedMpcSnapshot.DeciduousBareness,
	                      LastPushedMpcSnapshot.DeciduousBareness, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SpringBlossomWeight, CachedMpcSnapshot.SpringBlossomWeight,
	                      LastPushedMpcSnapshot.SpringBlossomWeight, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::RainIntensity, CachedMpcSnapshot.RainIntensity,
	                      LastPushedMpcSnapshot.RainIntensity, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SnowIntensity, CachedMpcSnapshot.SnowIntensity,
	                      LastPushedMpcSnapshot.SnowIntensity, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::AutumnLeafFallActive, CachedMpcSnapshot.AutumnLeafFallActive,
	                      LastPushedMpcSnapshot.AutumnLeafFallActive, bForce);
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::SimulationPaused, CachedMpcSnapshot.SimulationPaused,
	                      LastPushedMpcSnapshot.SimulationPaused, bForce);

	SetMpcVectorIfChanged(Mpc, MurimMpcParams::WindDirection, CachedMpcSnapshot.WindDirection,
	                      LastPushedMpcSnapshot.WindDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::SunDirection, CachedMpcSnapshot.SunDirection,
	                      LastPushedMpcSnapshot.SunDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::MoonDirection, CachedMpcSnapshot.MoonDirection,
	                      LastPushedMpcSnapshot.MoonDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::SeasonalFoliageTint, CachedMpcSnapshot.SeasonalFoliageTint,
	                      LastPushedMpcSnapshot.SeasonalFoliageTint, bForce);
	bHasPushedMpcSnapshot = true;
}

void UMurimTimeWeatherSubsystem::UpdateLightingAndVfx()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	const FWeatherBlendWeights WB = ComputeWeatherBlendWeights(CachedMpcSnapshot);

	DriveCelestialLights(CachedSunLight.Get(), CachedMoonLight.Get(), S, W, WB);
	DriveSkyLightAndFog(CachedSkyLight.Get(), CachedHeightFog.Get(), W, WB, CachedMpcSnapshot);
	DriveLocalFogVolumes(CachedLocalFogVolumes, W, CachedMpcSnapshot);

	if (const AMurimCameraRig* Rig = ResolveCameraRigCached())
	{
		const FMurimCameraPose& Pose = Rig->GetPose();
		const FVector FocusLoc(Pose.FocusXCm, Pose.FocusYCm, Pose.FocusZCm);
		const FVector EyeLoc = Rig->GetEyeWorldLocation();
		const FVector FrustumMidXY(FMath::Lerp(FocusLoc.X, EyeLoc.X, 0.25), FMath::Lerp(FocusLoc.Y, EyeLoc.Y, 0.25),
		                           FocusLoc.Z);
		const double PrecipAltCm = FMath::Clamp(Pose.ArmLengthCm * 0.16, 1100.0, 2200.0);

		UpdateVfxLocation(CachedValleyMistVfx.Get(), FVector(FocusLoc.X, FocusLoc.Y, FocusLoc.Z + 450.0));
		UpdateVfxLocation(CachedRainVfx.Get(), FVector(FocusLoc.X, FocusLoc.Y, FocusLoc.Z + 2400.0));
		UpdateVfxLocation(CachedSnowVfx.Get(), FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + PrecipAltCm));
		UpdateVfxLocation(CachedAutumnLeavesVfx.Get(),
		                  FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + PrecipAltCm));
		UpdateVfxLocation(CachedSpringPetalsVfx.Get(),
		                  FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + PrecipAltCm * 0.85));
		UpdateVfxLocation(CachedWindGustsVfx.Get(), FVector(FocusLoc.X, FocusLoc.Y, FocusLoc.Z + 520.0));
		UpdateVfxLocation(CachedFirefliesVfx.Get(), FVector(FocusLoc.X, FocusLoc.Y, FocusLoc.Z + 220.0));
	}

	const float SimSpeed = S.bSimulationPaused
	                           ? 0.0f
	                           : static_cast<float>(FMath::Min(static_cast<double>(ClockModel.GetSpeedMultiplier()),
	                                                           MurimConfigLimits::MaxVfxVisualSpeed));
	const FVector WindVec(S.WindDirection.X * S.WindStrength, S.WindDirection.Y * S.WindStrength, 0.0);

	UpdateNiagaraSystem(CachedValleyMistVfx.Get(), ComputeMistOnlyRate(CachedMpcSnapshot), SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedRainVfx.Get(), CachedMpcSnapshot.RainIntensity, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedSnowVfx.Get(), CachedMpcSnapshot.SnowIntensity, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedAutumnLeavesVfx.Get(), CachedMpcSnapshot.AutumnLeafFallActive, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedSpringPetalsVfx.Get(), ComputeSpringPetalsRate(CachedMpcSnapshot), SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedWindGustsVfx.Get(), ComputeWindGustsRate(CachedMpcSnapshot), SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedFirefliesVfx.Get(), ComputeFirefliesRate(W, CachedMpcSnapshot), SimSpeed, WindVec);
}

void UMurimTimeWeatherSubsystem::UpdateVfxLocation(UNiagaraComponent* Comp, const FVector& TargetLoc) const
{
	if (!Comp)
	{
		return;
	}
	if (AActor* Owner = Comp->GetOwner())
	{
		if (!TargetLoc.Equals(Owner->GetActorLocation(), 1.0))
		{
			Owner->SetActorLocation(TargetLoc);
		}
	}
}

AMurimCameraRig* UMurimTimeWeatherSubsystem::ResolveCameraRigCached()
{
	if (CachedCameraRig.IsValid())
	{
		return CachedCameraRig.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			CachedCameraRig = GM->GetCameraRig();
		}
	}
	return CachedCameraRig.Get();
}

void UMurimTimeWeatherSubsystem::UpdateNiagaraSystem(UNiagaraComponent* Comp, float SpawnRateScale, float SimSpeed,
                                                     const FVector& WindVec) const
{
	if (!Comp)
	{
		return;
	}
	Comp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, SpawnRateScale);
	Comp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, SimSpeed);
	Comp->SetVariableVec3(MurimNiagaraParams::WindVector, WindVec);
	const float TargetDilation = FMath::Max(0.0f, SimSpeed);
	if (!FMath::IsNearlyEqual(Comp->GetCustomTimeDilation(), TargetDilation, 1e-4f))
	{
		Comp->SetCustomTimeDilation(TargetDilation);
	}
	const bool bShouldPause = (SimSpeed <= 0.0f);
	if (Comp->IsPaused() != bShouldPause)
	{
		Comp->SetPaused(bShouldPause);
	}
	if (!bShouldPause && SpawnRateScale > 0.001f && !Comp->IsActive())
	{
		Comp->Activate(false);
	}
}

void UMurimTimeWeatherSubsystem::DeactivateInactiveWeatherVfx() const
{
	auto StopIfZero = [](UNiagaraComponent* Comp, float Rate)
	{
		if (Comp && Rate <= 0.001f)
		{
			Comp->DeactivateImmediate();
		}
	};
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	StopIfZero(CachedValleyMistVfx.Get(), ComputeMistOnlyRate(CachedMpcSnapshot));
	StopIfZero(CachedRainVfx.Get(), CachedMpcSnapshot.RainIntensity);
	StopIfZero(CachedSnowVfx.Get(), CachedMpcSnapshot.SnowIntensity);
	StopIfZero(CachedAutumnLeavesVfx.Get(), CachedMpcSnapshot.AutumnLeafFallActive);
	StopIfZero(CachedSpringPetalsVfx.Get(), ComputeSpringPetalsRate(CachedMpcSnapshot));
	StopIfZero(CachedWindGustsVfx.Get(), ComputeWindGustsRate(CachedMpcSnapshot));
	StopIfZero(CachedFirefliesVfx.Get(), ComputeFirefliesRate(W, CachedMpcSnapshot));
}

void UMurimTimeWeatherSubsystem::HandleApplicationDeactivated()
{
	HandleApplicationFocusLost();
}
