#include "Core/MurimTimeWeatherSubsystem.h"
#include "Async/Async.h"
#include "UnrealEngine.h"
#include "Camera/MurimGhostCamera.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "Engine/Light.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Hero/MurimHeroCharacter.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraActor.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceArrayFloat.h"
#include "NiagaraDataInterfaceArrayFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Scalability.h"
#include "Settings/MurimUserSettings.h"
#include "World/MurimBerthActor.h"
#include "World/MurimCityFallbackDataActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
// The map also has a mixed batch with two bank sites and twelve quay drains. Only the complete
// authored set may use the bank trajectory. Never use editor labels, camera distance or a cell ID.
void BindCrossingsBankRunoff(UNiagaraComponent* Comp)
{
	const UWorld* World = Comp->GetWorld();
	if (!World || UWorld::RemovePIEPrefix(World->GetMapName()) != FPaths::GetBaseFilename(MurimAssetPaths::CrossingsMap) ||
	    !Comp->GetAsset() || Comp->GetAsset()->GetPathName() != MurimAssetPaths::SJDrainVfx)
	{
		return;
	}
	const TArray<FVector> Sites = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
	    Comp, MurimNiagaraParams::SourceLocations);
	if (Sites.Num() != 5)
	{
		return;
	}
	UNiagaraSystem* Runoff =
	    TSoftObjectPtr<UNiagaraSystem>(FSoftObjectPath(MurimAssetPaths::CrossingsBankRunoff)).LoadSynchronous();
	if (!Runoff)
	{
		return;
	}
	const FNiagaraVariable Sources(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass()),
	                               MurimNiagaraParams::SourceLocations);
	const auto* Match =
	    Cast<UNiagaraDataInterfaceArrayPosition>(Runoff->GetExposedParameters().GetDataInterface(Sources));
	const TArray<FVector> Bounds = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector(
	    Comp, MurimNiagaraParams::SourceExtents);
	if (!Match || Match->PositionData.Num() != Sites.Num() || Bounds.Num() != Sites.Num())
	{
		return;
	}
	for (int32 I = 0; I < Sites.Num(); ++I)
	{
		if (!Match->PositionData[I].Equals(FVector3f(Sites[I]), 0.01f) || !Bounds[I].Equals(FVector(30.0), 0.01))
		{
			return;
		}
	}
	// Preserve both per-component data interfaces and clock overrides. Rebinding skips this component
	// because it already has the runoff asset. The SJ_Drain tag continues to drive its normal rain gate.
	Comp->SetAsset(Runoff, /*bResetExistingOverrideParameters=*/false);
}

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

FVector ToSafeNormalVector(const FMurimVec3& V)
{
	return FVector(V.X, V.Y, V.Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
}

float ComputeMistOnlyRate(const FMurimMpcParameterSnapshot& Mpc)
{
	if (Mpc.RainIntensity >= 0.15f || Mpc.SnowIntensity >= 0.15f)
	{
		return 0.0f;
	}
	return FMath::Clamp((Mpc.MistDensity - 0.10f) / 0.75f, 0.0f, 1.0f);
}

float ComputeCombinedValleyMistRate(const FMurimMpcParameterSnapshot& Mpc)
{
	return FMath::Max(ComputeMistOnlyRate(Mpc), 0.45f * FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f));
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

struct FMpcScalarField
{
	const FName* ParamName;
	float FMurimMpcParameterSnapshot::* Field;
};

struct FMpcVectorField
{
	const FName* ParamName;
	FLinearColor FMurimMpcParameterSnapshot::* Field;
};

// Every scalar pushed as is. UrbanLightWeight is pushed on its own because the lamp test can override it.
const FMpcScalarField MpcScalarFields[] = {
    {&MurimMpcParams::TimeOfDay01, &FMurimMpcParameterSnapshot::TimeOfDay01},
    {&MurimMpcParams::SeasonIndex, &FMurimMpcParameterSnapshot::SeasonIndex},
    {&MurimMpcParams::SeasonProgress, &FMurimMpcParameterSnapshot::SeasonProgress},
    {&MurimMpcParams::Wetness, &FMurimMpcParameterSnapshot::Wetness},
    {&MurimMpcParams::SnowCover, &FMurimMpcParameterSnapshot::SnowCover},
    {&MurimMpcParams::FrostLevel, &FMurimMpcParameterSnapshot::FrostLevel},
    {&MurimMpcParams::MistDensity, &FMurimMpcParameterSnapshot::MistDensity},
    {&MurimMpcParams::CloudCoverage, &FMurimMpcParameterSnapshot::CloudCoverage},
    {&MurimMpcParams::WindStrength, &FMurimMpcParameterSnapshot::WindStrength},
    {&MurimMpcParams::WindTime, &FMurimMpcParameterSnapshot::WindTime},
    {&MurimMpcParams::DeciduousBareness, &FMurimMpcParameterSnapshot::DeciduousBareness},
    {&MurimMpcParams::SpringBlossomWeight, &FMurimMpcParameterSnapshot::SpringBlossomWeight},
    {&MurimMpcParams::RainIntensity, &FMurimMpcParameterSnapshot::RainIntensity},
    {&MurimMpcParams::SnowIntensity, &FMurimMpcParameterSnapshot::SnowIntensity},
    {&MurimMpcParams::AutumnLeafFallActive, &FMurimMpcParameterSnapshot::AutumnLeafFallActive},
    {&MurimMpcParams::SimulationPaused, &FMurimMpcParameterSnapshot::SimulationPaused},
    {&MurimMpcParams::PuddleFill, &FMurimMpcParameterSnapshot::PuddleFill},
    {&MurimMpcParams::MorningMistWeight, &FMurimMpcParameterSnapshot::MorningMistWeight},
    {&MurimMpcParams::SunbeamIntensity, &FMurimMpcParameterSnapshot::SunbeamIntensity},
    {&MurimMpcParams::WarmFloraActivity, &FMurimMpcParameterSnapshot::WarmFloraActivity},
    {&MurimMpcParams::WarmFloraYellowing, &FMurimMpcParameterSnapshot::WarmFloraYellowing},
    {&MurimMpcParams::BlossomPetalWeight, &FMurimMpcParameterSnapshot::BlossomPetalWeight},
    {&MurimMpcParams::SunlitMoteWeight, &FMurimMpcParameterSnapshot::SunlitMoteWeight},
    {&MurimMpcParams::FireflyWeight, &FMurimMpcParameterSnapshot::FireflyWeight},
    {&MurimMpcParams::WindGustStrength, &FMurimMpcParameterSnapshot::WindGustStrength},
};

const FMpcVectorField MpcVectorFields[] = {
    {&MurimMpcParams::WindDirection, &FMurimMpcParameterSnapshot::WindDirection},
    {&MurimMpcParams::SunDirection, &FMurimMpcParameterSnapshot::SunDirection},
    {&MurimMpcParams::MoonDirection, &FMurimMpcParameterSnapshot::MoonDirection},
    {&MurimMpcParams::SeasonalFoliageTint, &FMurimMpcParameterSnapshot::SeasonalFoliageTint},
    {&MurimMpcParams::ShelterBoundsMinMax, &FMurimMpcParameterSnapshot::ShelterBoundsMinMax},
};

FTimePhaseWeights ComputeTimePhaseWeights(float Time01)
{
	FTimePhaseWeights W;
	// Aligned with 43,200-tick boundaries: Dawn [9000,12600), Day [12600,32400), Dusk [32400,36000), Night rest.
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
	bool bEnableLightShaftOcclusion = false;
	bool bEnableLightShaftBloom = false;
	float BloomScale = 0.0f;
	float BloomMaxBrightness = 1.85f;
	float BloomThreshold = 0.45f;
	FColor BloomTint = FColor(255, 228, 185, 255);
	float OcclusionMaskDarkness = 0.55f;
	float VolumetricScatteringIntensity = 1.55f;
	float DiffuseScale = 1.0f;
	float SpecularScale = 1.0f;
	float LightSourceAngle = -1.0f;
	bool bCastCloudShadows = false;
	float CloudShadowStrength = 0.42f;
	float CloudShadowExtent = 45.0f;
	bool bSuppressShadows = false;
	bool bForceImmediate = false;
};

struct FCelestialLights
{
	ADirectionalLight* Sun = nullptr;
	ADirectionalLight* Moon = nullptr;
	bool bForceImmediate = false;
};

struct FFogTolerances
{
	float Dens = 1e-4f;
	float Falloff = 1e-3f;
	float Scalar = 1e-3f;
	float Color = 1e-4f;
	float Dist = 1.0f;
};

FFogTolerances MakeFogTolerances(bool bForceImmediate)
{
	if (bForceImmediate)
	{
		return FFogTolerances{1e-6f, 1e-5f, 1e-4f, 1e-4f, 1e-2f};
	}
	return FFogTolerances{1e-4f, 1e-3f, 1e-3f, 1e-4f, 1.0f};
}

FBox ComputeShelterWorldBounds(const AMurimInteriorShelterVolume& Volume)
{
	const UBoxComponent* Box = Volume.GetShelterBoxComponent();
	if (!Box)
	{
		return FBox(ForceInit);
	}
	const FVector Extent = Box->GetUnscaledBoxExtent();
	return FBox(-Extent, Extent).TransformBy(Box->GetComponentTransform()).ExpandBy(1.0);
}

bool ShouldStepBerthThisFrame(const AMurimBerthActor& Berth, const FVector& CamLoc, uint32 Idx, uint32 StepSlice,
                              double& OutDistSqCm)
{
	constexpr double NearDistSqCm = 4000.0 * 4000.0;  // <= 40 m: every 2nd frame (~30 Hz) staggered
	constexpr double MidDistSqCm = 10000.0 * 10000.0; // 40..100 m: every 4th frame (~15 Hz) staggered
	constexpr double FarDistSqCm = 26000.0 * 26000.0; // 100..260 m: every 8th frame staggered; > 260 m: paused
	OutDistSqCm = FVector::DistSquared(CamLoc, Berth.GetActorLocation());
	if (OutDistSqCm > FarDistSqCm)
	{
		return false;
	}
	if (OutDistSqCm > NearDistSqCm && !Berth.WasRecentlyRendered(0.5f))
	{
		return false;
	}
	if (OutDistSqCm > MidDistSqCm)
	{
		return (Idx & 7u) == (StepSlice & 7u);
	}
	if (OutDistSqCm > NearDistSqCm)
	{
		return (Idx & 3u) == (StepSlice & 3u);
	}
	return (Idx & 1u) == (StepSlice & 1u);
}

struct FBerthStepQuery
{
	FVector CamLoc = FVector::ZeroVector;
	uint32 StepSlice = 0;
	bool bHasView = false;
	bool bForceAll = false;
	bool bUseDistanceLod = false;
};

bool ResolveBerthStepDistance(const AMurimBerthActor& Berth, uint32 Idx, const FBerthStepQuery& Query,
                              double& OutDistCm)
{
	constexpr double FarDistSqCm = 26000.0 * 26000.0;
	if (Query.bForceAll || !Query.bHasView)
	{
		OutDistCm = 0.0;
		return true;
	}
	double DistSqCm = 0.0;
	if (Query.bUseDistanceLod)
	{
		if (!ShouldStepBerthThisFrame(Berth, Query.CamLoc, Idx, Query.StepSlice, DistSqCm))
		{
			return false;
		}
	}
	else
	{
		DistSqCm = FVector::DistSquared(Query.CamLoc, Berth.GetActorLocation());
		if (DistSqCm > FarDistSqCm)
		{
			return false;
		}
	}
	OutDistCm = FMath::Sqrt(DistSqCm);
	return true;
}

template <typename TSetting, int32 N>
void ResolveCityCVarsOnce(const TSetting (&Settings)[N], IConsoleVariable* (&OutVars)[N], bool& bResolved)
{
	if (bResolved)
	{
		return;
	}
	for (int32 Idx = 0; Idx < N; ++Idx)
	{
		OutVars[Idx] = IConsoleManager::Get().FindConsoleVariable(Settings[Idx].Name);
	}
	bResolved = true;
}

void SetCityScalabilityCVar(IConsoleVariable* Variable, float Value, FName Tag)
{
	if (!Variable)
	{
		return;
	}
	const EConsoleVariableFlags Priority = static_cast<EConsoleVariableFlags>(Variable->GetFlags() & ECVF_SetByMask);
	if (Priority <= ECVF_SetByScalability && !FMath::IsNearlyEqual(Variable->GetFloat(), Value, 1e-4f))
	{
		Variable->Set(Value, ECVF_SetByScalability, Tag);
	}
}

void UnsetCityScalabilityCVar(IConsoleVariable* Variable, FName Tag)
{
	if (Variable)
	{
		Variable->Unset(ECVF_SetByScalability, Tag);
	}
}

bool ShouldUpdateSkyColor(const FColor& Current, const FColor& Target, bool bExact)
{
	if (bExact)
	{
		return Current != Target;
	}
	constexpr int32 ChannelDeadband = 2;
	return FMath::Abs(static_cast<int32>(Current.R) - static_cast<int32>(Target.R)) >= ChannelDeadband ||
	       FMath::Abs(static_cast<int32>(Current.G) - static_cast<int32>(Target.G)) >= ChannelDeadband ||
	       FMath::Abs(static_cast<int32>(Current.B) - static_cast<int32>(Target.B)) >= ChannelDeadband;
}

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

void ApplyDirectionalCloudShadows(UDirectionalLightComponent* DirComp, const FDirLightDriveParams& Params)
{
	const float StrengthTol = Params.bForceImmediate ? 1e-4f : 0.03f;
	const float ExtentTol = Params.bForceImmediate ? 1e-3f : 0.01f;
	bool bCloudDirty = false;
	if (static_cast<bool>(DirComp->bCastCloudShadows) != Params.bCastCloudShadows)
	{
		DirComp->bCastCloudShadows = Params.bCastCloudShadows;
		bCloudDirty = true;
	}
	if (Params.bCastCloudShadows &&
	    !FMath::IsNearlyEqual(DirComp->CloudShadowStrength, Params.CloudShadowStrength, StrengthTol))
	{
		DirComp->CloudShadowStrength = Params.CloudShadowStrength;
		bCloudDirty = true;
	}
	if (Params.bCastCloudShadows &&
	    !FMath::IsNearlyEqual(DirComp->CloudShadowExtent, Params.CloudShadowExtent, ExtentTol))
	{
		DirComp->CloudShadowExtent = Params.CloudShadowExtent;
		bCloudDirty = true;
	}
	if (bCloudDirty)
	{
		DirComp->MarkRenderStateDirty();
	}
}

void ApplyDirectionalLightShafts(UDirectionalLightComponent* DirComp, const FDirLightDriveParams& Params, bool bActive)
{
	const float Tol = Params.bForceImmediate ? 1e-4f : 0.01f;
	const bool bAllowAtmo = bActive && Params.bAllowAtmosphereSunLight;
	if (static_cast<bool>(DirComp->bAtmosphereSunLight) != bAllowAtmo)
	{
		DirComp->SetAtmosphereSunLight(bAllowAtmo);
	}
	if (static_cast<bool>(DirComp->bEnableLightShaftOcclusion) != Params.bEnableLightShaftOcclusion)
	{
		DirComp->SetEnableLightShaftOcclusion(Params.bEnableLightShaftOcclusion);
	}
	if (static_cast<bool>(DirComp->bEnableLightShaftBloom) != Params.bEnableLightShaftBloom)
	{
		DirComp->SetEnableLightShaftBloom(Params.bEnableLightShaftBloom);
	}
	if (!FMath::IsNearlyEqual(DirComp->BloomScale, Params.BloomScale, Tol))
	{
		DirComp->SetBloomScale(Params.BloomScale);
	}
	if (!FMath::IsNearlyEqual(DirComp->BloomMaxBrightness, Params.BloomMaxBrightness, Tol))
	{
		DirComp->SetBloomMaxBrightness(Params.BloomMaxBrightness);
	}
	if (!FMath::IsNearlyEqual(DirComp->OcclusionMaskDarkness, Params.OcclusionMaskDarkness, Tol))
	{
		DirComp->SetOcclusionMaskDarkness(Params.OcclusionMaskDarkness);
	}
	if (!FMath::IsNearlyEqual(DirComp->OcclusionDepthRange, 160000.0f, 1.0f))
	{
		DirComp->SetOcclusionDepthRange(160000.0f);
	}
	if (Params.LightSourceAngle > 0.0f && !FMath::IsNearlyEqual(DirComp->LightSourceAngle, Params.LightSourceAngle, Tol))
	{
		DirComp->SetLightSourceAngle(Params.LightSourceAngle);
	}
	ApplyDirectionalCloudShadows(DirComp, Params);
}

void ApplyLightShaftAndSpecularSettings(ULightComponent* LightComp, const FDirLightDriveParams& Params, bool bActive)
{
	const float Tol = Params.bForceImmediate ? 1e-4f : 0.01f;
	const float SpecTol = Params.bForceImmediate ? 1e-4f : 0.03f;
	const float DiffuseTol = Params.bForceImmediate ? 1e-3f : 0.01f;
	if (!FMath::IsNearlyEqual(LightComp->SpecularScale, Params.SpecularScale, SpecTol))
	{
		LightComp->SpecularScale = Params.SpecularScale;
		LightComp->MarkRenderStateDirty();
	}
	if (!FMath::IsNearlyEqual(LightComp->DiffuseScale, Params.DiffuseScale, DiffuseTol))
	{
		LightComp->SetDiffuseScale(Params.DiffuseScale);
	}
	const float TargetVolScatter = bActive ? Params.VolumetricScatteringIntensity : 0.0f;
	if (!FMath::IsNearlyEqual(LightComp->VolumetricScatteringIntensity, TargetVolScatter, Tol))
	{
		LightComp->SetVolumetricScatteringIntensity(TargetVolScatter);
	}
	if (!FMath::IsNearlyEqual(LightComp->BloomThreshold, Params.BloomThreshold, Tol))
	{
		LightComp->SetBloomThreshold(Params.BloomThreshold);
	}
	if (LightComp->BloomTint != Params.BloomTint)
	{
		LightComp->SetBloomTint(Params.BloomTint);
	}
	if (UDirectionalLightComponent* DirComp = Cast<UDirectionalLightComponent>(LightComp))
	{
		ApplyDirectionalLightShafts(DirComp, Params, bActive);
	}
}

void ApplyDirectionalLightRotation(ADirectionalLight& Light, const FMurimVec3& RawDir,
                                   const FDirLightDriveParams& Params, bool bSnapExact)
{
	FVector SourceDir = ToSafeNormalVector(RawDir);
	if (Params.MinUpZ > -0.99f && SourceDir.Z < Params.MinUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MinUpZ);
	}
	if (Params.MaxUpZ < 0.99f && SourceDir.Z > Params.MaxUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MaxUpZ);
	}
	const FRotator TargetRot = (-SourceDir).Rotation();
	const float RotTolDeg = bSnapExact ? 0.02f : 0.5f;
	if (!Light.GetActorRotation().Equals(TargetRot, RotTolDeg))
	{
		Light.SetActorRotation(TargetRot);
	}
}

bool DoesDirectionalLightCastShadow(const FDirLightDriveParams& Params, bool bActive)
{
	return bActive && !Params.bSuppressShadows && (Params.DiffuseScale > 0.01f || Params.SpecularScale > 0.01f);
}

void ApplyDirectionalLight(ADirectionalLight* Light, const FMurimVec3& RawDir, const FDirLightDriveParams& Params)
{
	if (!Light)
	{
		return;
	}
	ULightComponent* LightComp = Light->GetLightComponent();
	const bool bActive = Params.Intensity > 0.01f;
	const bool bActiveChanged = !LightComp || (LightComp->IsVisible() != bActive);
	const bool bSnapExact = Params.bForceImmediate || bActiveChanged;
	if (bActive || bSnapExact)
	{
		ApplyDirectionalLightRotation(*Light, RawDir, Params, bSnapExact);
	}
	if (!LightComp)
	{
		return;
	}
	const float TargetIntensity = bActive ? Params.Intensity : 0.0f;
	if (!FMath::IsNearlyEqual(LightComp->Intensity, TargetIntensity, 0.005f))
	{
		LightComp->SetIntensity(TargetIntensity);
	}
	if (LightComp->LightColor != Params.Color.ToFColor(true))
	{
		LightComp->SetLightColor(Params.Color);
	}
	if (LightComp->IsVisible() != bActive)
	{
		LightComp->SetVisibility(bActive);
	}
	const bool bWantShadows = DoesDirectionalLightCastShadow(Params, bActive);
	if (static_cast<bool>(LightComp->CastShadows) != bWantShadows)
	{
		LightComp->SetCastShadows(bWantShadows);
	}
	ApplyLightShaftAndSpecularSettings(LightComp, Params, bActive);
}

FFogTargetParams ComputeFogParams(const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	const FLinearColor DayFogCol(0.69f, 0.79f, 0.89f, 1.0f);
	const FLinearColor DawnFogCol(0.86f, 0.72f, 0.62f, 1.0f);
	const FLinearColor DuskFogCol(0.88f, 0.60f, 0.44f, 1.0f);
	const FLinearColor NightFogCol(0.035f, 0.048f, 0.075f, 1.0f);

	FFogTargetParams ClearFog;
	ClearFog.Density = 0.0044f * W.Day + 0.0040f * W.Twilight + 0.0028f * W.Night;
	ClearFog.StartDistance = 10500.0f * W.Day + 13500.0f * W.Twilight + 18000.0f * W.Night;
	ClearFog.MaxOpacity = 0.54f * W.Day + 0.48f * W.Twilight + 0.36f * W.Night;
	ClearFog.Color = DayFogCol * W.Day + DawnFogCol * W.Dawn + DuskFogCol * W.Dusk + NightFogCol * W.Night;

	const float MorningMist = FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f);
	if (MorningMist > 0.001f)
	{
		ClearFog.Density += 0.0022f * MorningMist;
		ClearFog.StartDistance = FMath::Lerp(ClearFog.StartDistance, 14000.0f, MorningMist);
		ClearFog.MaxOpacity = FMath::Lerp(ClearFog.MaxOpacity, 0.36f, MorningMist);
	}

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
	WeatherFog.StartDistance = (MistW * 14000.0f + RainW * 18000.0f + SnowW * 18000.0f) * InvSum;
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

FDirLightDriveParams BuildSunDriveParams(const FTimePhaseWeights& W, const FWeatherBlendWeights& WB, float Sunbeam)
{
	const FLinearColor DayColor(1.00f, 0.96f, 0.89f, 1.0f);
	const FLinearColor DawnColor(1.00f, 0.81f, 0.54f, 1.0f);
	const FLinearColor DuskColor(1.00f, 0.62f, 0.32f, 1.0f);
	const FLinearColor ClearSunColor =
	    (W.SunUp > 0.001f) ? (DayColor * W.Day + DawnColor * W.Dawn + DuskColor * W.Dusk) * (1.0f / W.SunUp) : DayColor;
	const float ClearSunIntensity = 9.4f * W.Day + 6.4f * W.Dawn + 6.8f * W.Dusk;
	const FLinearColor OvercastSunColor = FLinearColor(0.82f, 0.89f, 0.98f, 1.0f) * WB.PlainOvercastBlend +
	                                      FLinearColor(0.84f, 0.89f, 0.96f, 1.0f) * WB.RainBlend +
	                                      FLinearColor(0.94f, 0.97f, 1.00f, 1.0f) * WB.SnowBlend;
	const float OvercastSunIntensity =
	    (2.55f * WB.PlainOvercastBlend + 2.90f * WB.RainBlend + 4.2f * WB.SnowBlend) * W.SunUp;

	FDirLightDriveParams SunParams;
	SunParams.Color = FMath::Lerp(ClearSunColor, OvercastSunColor, WB.EffectiveLightAlpha);
	SunParams.Intensity = FMath::Lerp(ClearSunIntensity, OvercastSunIntensity, WB.EffectiveLightAlpha);
	SunParams.bEnableLightShaftOcclusion = true;
	SunParams.bEnableLightShaftBloom = (Sunbeam > 0.05f) && (SunParams.Intensity > 0.01f);
	SunParams.BloomScale = SunParams.bEnableLightShaftBloom ? (0.28f * Sunbeam) : 0.0f;
	SunParams.BloomMaxBrightness = 1.85f;
	SunParams.BloomThreshold = 0.42f;
	SunParams.BloomTint = (FLinearColor(1.00f, 0.86f, 0.64f, 1.0f) * W.Twilight +
	                       FLinearColor(1.00f, 0.96f, 0.84f, 1.0f) * (1.0f - W.Twilight))
	                          .ToFColor(true);
	SunParams.OcclusionMaskDarkness = FMath::Lerp(0.75f, 0.46f, Sunbeam);
	SunParams.VolumetricScatteringIntensity = 1.55f + 1.15f * W.Twilight;
	SunParams.SpecularScale = 1.0f;
	SunParams.bCastCloudShadows = true;
	SunParams.CloudShadowStrength =
	    (W.SunUp > 0.001f) ? (FMath::Lerp(0.34f, 0.10f, WB.EffectiveLightAlpha) * W.SunUp) : 0.0f;
	SunParams.CloudShadowExtent = 32.0f;
	if (W.SunUp > 0.001f)
	{
		SunParams.MinUpZ = 0.26f * FMath::SmoothStep(0.0f, 0.20f, W.SunUp);
		SunParams.MaxUpZ = 0.81f;
		SunParams.bAllowAtmosphereSunLight = (SunParams.Intensity > 0.01f);
	}
	else
	{
		SunParams.MinUpZ = -1.0f;
		SunParams.MaxUpZ = -0.22f;
		SunParams.Intensity = 0.0f;
		SunParams.bAllowAtmosphereSunLight = false;
	}
	return SunParams;
}

void DriveCelestialLights(const FCelestialLights& Lights, const FMurimWorldEnvironmentSnapshot& Snapshot,
                          const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	const FWeatherBlendWeights WB = ComputeWeatherBlendWeights(Mpc);
	const float Sunbeam = FMath::Clamp(Mpc.SunbeamIntensity, 0.0f, 1.0f);
	FDirLightDriveParams SunParams = BuildSunDriveParams(W, WB, Sunbeam);
	SunParams.bForceImmediate = Lights.bForceImmediate;
	ApplyDirectionalLight(Lights.Sun, Snapshot.SunDirection, SunParams);

	const float MoonWeatherScale = FMath::Lerp(1.0f, 0.50f, WB.EffectiveLightAlpha);
	FDirLightDriveParams MoonParams;
	MoonParams.Color = FLinearColor(0.48f, 0.62f, 0.92f, 1.0f);
	MoonParams.Intensity = 0.28f * W.Night * MoonWeatherScale;
	MoonParams.SpecularScale = 3.00f;
	MoonParams.VolumetricScatteringIntensity = 0.0f;
	MoonParams.MinUpZ = (W.Night > 0.001f) ? 0.44f : -1.0f;
	MoonParams.MaxUpZ = (W.Night > 0.001f) ? 0.54f : 1.0f;
	MoonParams.bAllowAtmosphereSunLight = false;
	MoonParams.LightSourceAngle = 1.8f;
	MoonParams.bForceImmediate = Lights.bForceImmediate;
	ApplyDirectionalLight(Lights.Moon, Snapshot.MoonDirection, MoonParams);
}

void DriveSkyLight(ASkyLight* SkyLightActor, const FTimePhaseWeights& W, const FWeatherBlendWeights& WB,
                   bool bLowTierIndirectBounce)
{
	USkyLightComponent* SkyComp = SkyLightActor ? SkyLightActor->GetLightComponent() : nullptr;
	if (!SkyComp)
	{
		return;
	}
	const float ClearSkyInt = 0.92f * W.Day + 1.25f * W.Dawn + 0.85f * W.Dusk + 0.045f * W.Night;
	const FLinearColor ClearSkyCol =
	    FLinearColor(0.72f, 0.82f, 0.96f, 1.0f) * W.Day + FLinearColor(0.62f, 0.74f, 0.96f, 1.0f) * W.Dawn +
	    FLinearColor(0.48f, 0.56f, 0.86f, 1.0f) * W.Dusk + FLinearColor(0.34f, 0.44f, 0.66f, 1.0f) * W.Night;

	const float DayOvercastInt = 3.45f * WB.PlainOvercastBlend + 2.75f * WB.RainBlend + 1.50f * WB.SnowBlend;
	const FLinearColor DayOvercastCol = FLinearColor(0.85f, 0.90f, 0.95f, 1.0f) * WB.PlainOvercastBlend +
	                                    FLinearColor(0.74f, 0.82f, 0.91f, 1.0f) * WB.RainBlend +
	                                    FLinearColor(0.86f, 0.91f, 0.98f, 1.0f) * WB.SnowBlend;

	const float OvercastSkyInt = FMath::Lerp(DayOvercastInt, 0.055f, W.Night);
	const FLinearColor OvercastSkyCol = FMath::Lerp(DayOvercastCol, FLinearColor(0.28f, 0.36f, 0.54f, 1.0f), W.Night);

	const float TargetInt = FMath::Lerp(ClearSkyInt, OvercastSkyInt, WB.EffectiveLightAlpha);
	const FLinearColor TargetCol = FMath::Lerp(ClearSkyCol, OvercastSkyCol, WB.EffectiveLightAlpha);
	if (!FMath::IsNearlyEqual(SkyComp->Intensity, TargetInt, 0.002f))
	{
		SkyComp->SetIntensity(TargetInt);
	}
	if (SkyComp->LightColor != TargetCol.ToFColor(true))
	{
		SkyComp->SetLightColor(TargetCol);
	}

	// Low tier (r.Lumen.DiffuseIndirect.Allow=0): bLowerHemisphereIsBlack MUST be false so LowerHemisphereColor lifts
	// interior bounce (EC-15).
	const bool bTargetLowerHemiBlack = !bLowTierIndirectBounce;
	const FLinearColor TargetLowerHemi =
	    bLowTierIndirectBounce ? FLinearColor(0.20f, 0.18f, 0.15f, 1.0f) : FLinearColor::Black;
	if (static_cast<bool>(SkyComp->bLowerHemisphereIsBlack) != bTargetLowerHemiBlack)
	{
		SkyComp->bLowerHemisphereIsBlack = bTargetLowerHemiBlack;
		SkyComp->MarkRenderStateDirty();
	}
	if (!SkyComp->LowerHemisphereColor.Equals(TargetLowerHemi, 1e-3f))
	{
		SkyComp->SetLowerHemisphereColor(TargetLowerHemi);
	}
	const float ClearIndirect = 2.20f * W.Day + 1.85f * W.Twilight + 0.32f * W.Night;
	const float TargetIndirect = FMath::Lerp(ClearIndirect, 1.75f, WB.EffectiveLightAlpha);
	if (!FMath::IsNearlyEqual(SkyComp->IndirectLightingIntensity, TargetIndirect, 0.005f))
	{
		SkyComp->SetIndirectLightingIntensity(TargetIndirect);
	}
}

void DrivePostProcessVolume(APostProcessVolume* PostProcessActor, const FTimePhaseWeights& W,
                            const FWeatherBlendWeights& WB)
{
	if (!PostProcessActor)
	{
		return;
	}
	FPostProcessSettings& Settings = PostProcessActor->Settings;
	const float TargetSkyLeaking =
	    FMath::Lerp(0.08f * W.Day + 0.04f * W.Twilight, 0.03f * W.Day, WB.EffectiveLightAlpha);
	const float TargetMinEV100 = -0.65f * W.Day - 0.55f * W.Twilight + 0.35f * W.Night;
	const float TargetMaxEV100 = FMath::Lerp(2.15f, 3.10f, W.Night);
	const float TargetAutoExposureBias = 0.10f * W.Dusk - 0.35f * W.Night;
	const float TargetFilmToe = FMath::Lerp(0.24f, 0.39f, W.Night);

	if (!Settings.bOverride_LumenSkylightLeaking ||
	    !FMath::IsNearlyEqual(Settings.LumenSkylightLeaking, TargetSkyLeaking, 1e-3f))
	{
		Settings.bOverride_LumenSkylightLeaking = true;
		Settings.LumenSkylightLeaking = TargetSkyLeaking;
	}
	if (!Settings.bOverride_AutoExposureMinBrightness ||
	    !FMath::IsNearlyEqual(Settings.AutoExposureMinBrightness, TargetMinEV100, 1e-3f))
	{
		Settings.bOverride_AutoExposureMinBrightness = true;
		Settings.AutoExposureMinBrightness = TargetMinEV100;
	}
	if (!Settings.bOverride_AutoExposureMaxBrightness ||
	    !FMath::IsNearlyEqual(Settings.AutoExposureMaxBrightness, TargetMaxEV100, 1e-3f))
	{
		Settings.bOverride_AutoExposureMaxBrightness = true;
		Settings.AutoExposureMaxBrightness = TargetMaxEV100;
	}
	if (!Settings.bOverride_AutoExposureBias ||
	    !FMath::IsNearlyEqual(Settings.AutoExposureBias, TargetAutoExposureBias, 1e-3f))
	{
		Settings.bOverride_AutoExposureBias = true;
		Settings.AutoExposureBias = TargetAutoExposureBias;
	}
	if (!Settings.bOverride_FilmToe || !FMath::IsNearlyEqual(Settings.FilmToe, TargetFilmToe, 1e-3f))
	{
		Settings.bOverride_FilmToe = true;
		Settings.FilmToe = TargetFilmToe;
	}
}

void DriveHeightFog(AExponentialHeightFog* FogActor, const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	UExponentialHeightFogComponent* FogComp = FogActor ? FogActor->GetComponent() : nullptr;
	if (!FogComp)
	{
		return;
	}
	const FFogTargetParams Fog = ComputeFogParams(W, Mpc);
	if (!FMath::IsNearlyEqual(FogComp->FogDensity, Fog.Density, 1e-5f))
	{
		FogComp->SetFogDensity(Fog.Density);
	}
	if (!FMath::IsNearlyEqual(FogComp->StartDistance, Fog.StartDistance, 1.0f))
	{
		FogComp->SetStartDistance(Fog.StartDistance);
	}
	if (!FMath::IsNearlyEqual(FogComp->FogMaxOpacity, Fog.MaxOpacity, 1e-4f))
	{
		FogComp->SetFogMaxOpacity(Fog.MaxOpacity);
	}
	if (!FogComp->FogInscatteringLuminance.Equals(Fog.Color, 1e-4f))
	{
		FogComp->SetFogInscatteringColor(Fog.Color);
	}

	const float EffectiveVolMist = FMath::Max(FMath::Clamp((Mpc.MistDensity - 0.05f) / 0.80f, 0.0f, 1.0f),
	                                          0.70f * FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f));
	const float VolExtinction = FMath::Lerp(0.62f, 1.65f, EffectiveVolMist) * FMath::Lerp(1.0f, 1.20f, W.Twilight) *
	                            FMath::Lerp(1.0f, 0.72f, W.Night);
	if (!FMath::IsNearlyEqual(FogComp->VolumetricFogExtinctionScale, VolExtinction, 1e-4f))
	{
		FogComp->SetVolumetricFogExtinctionScale(VolExtinction);
	}
	const FColor VolAlbedo = Fog.Color.ToFColor(true);
	if (FogComp->VolumetricFogAlbedo != VolAlbedo)
	{
		FogComp->SetVolumetricFogAlbedo(VolAlbedo);
	}

	const bool bIsWinter = (FMath::RoundToInt(Mpc.SeasonIndex) == static_cast<int32>(EMurimSeason::Winter));
	const float PrecipW = FMath::Clamp(Mpc.RainIntensity + Mpc.SnowIntensity, 0.0f, 1.0f);
	const float SecondaryFactor = (!bIsWinter) ? (W.Day * (1.0f - PrecipW)) : 0.0f;
	FExponentialHeightFogData TargetSecondFog;
	TargetSecondFog.FogDensity = 0.0060f * SecondaryFactor;
	TargetSecondFog.FogHeightFalloff = 0.045f;
	TargetSecondFog.FogHeightOffset = 1400.0f * SecondaryFactor;
	if (!FMath::IsNearlyEqual(FogComp->SecondFogData.FogDensity, TargetSecondFog.FogDensity, 1e-6f) ||
	    !FMath::IsNearlyEqual(FogComp->SecondFogData.FogHeightFalloff, TargetSecondFog.FogHeightFalloff, 1e-5f) ||
	    !FMath::IsNearlyEqual(FogComp->SecondFogData.FogHeightOffset, TargetSecondFog.FogHeightOffset, 1e-2f))
	{
		FogComp->SetSecondFogData(TargetSecondFog);
	}
}

FLinearColor AirColor(const float (&Channels)[3])
{
	return FLinearColor(Channels[0], Channels[1], Channels[2], 1.0f);
}

void ApplyAirToLights(const FCelestialLights& Lights, const FMurimWorldEnvironmentSnapshot& Snapshot,
                      const FTimePhaseWeights& W, const FMurimAirState& Air)
{
	const bool bSunUp = W.SunUp > 0.001f;
	FDirLightDriveParams Sun;
	Sun.Intensity = bSunUp ? Air.SunLux : 0.0f;
	Sun.Color = AirColor(Air.SunColor);
	Sun.LightSourceAngle = Air.SunSourceAngleDeg;
	Sun.VolumetricScatteringIntensity = Air.SunVolumetric;
	Sun.DiffuseScale = Air.SunDirect;
	Sun.SpecularScale = Air.SunDirect * Air.SunSpecular;
	Sun.bEnableLightShaftOcclusion = false;
	Sun.bEnableLightShaftBloom = false;
	Sun.bCastCloudShadows = bSunUp && Air.SunCloudShadow > 0.01f;
	Sun.CloudShadowStrength = Air.SunCloudShadow;
	Sun.CloudShadowExtent = 32.0f;
	Sun.bAllowAtmosphereSunLight = bSunUp && Sun.Intensity > 0.01f;
	Sun.MinUpZ = bSunUp ? Air.SunMinUp * FMath::SmoothStep(0.0f, 0.20f, W.SunUp) : -1.0f;
	Sun.MaxUpZ = bSunUp ? 0.81f : -0.22f;
	Sun.bForceImmediate = Lights.bForceImmediate;
	ApplyDirectionalLight(Lights.Sun, Snapshot.SunDirection, Sun);

	const bool bSunCastsShadow = DoesDirectionalLightCastShadow(Sun, bSunUp && Sun.Intensity > 0.01f);
	FDirLightDriveParams Moon;
	Moon.Intensity = Air.MoonLux * W.Night;
	Moon.Color = AirColor(Air.MoonColor);
	Moon.LightSourceAngle = 1.8f;
	Moon.VolumetricScatteringIntensity = 0.5f;
	Moon.MinUpZ = (W.Night > 0.001f) ? 0.44f : -1.0f;
	Moon.MaxUpZ = (W.Night > 0.001f) ? 0.60f : 1.0f;
	Moon.bSuppressShadows = bSunCastsShadow;
	Moon.bForceImmediate = Lights.bForceImmediate;
	ApplyDirectionalLight(Lights.Moon, Snapshot.MoonDirection, Moon);
}

void ApplyAirToSky(USkyLightComponent* Sky, USkyAtmosphereComponent* Atmosphere, const FMurimAirState& Air,
                   bool bLowTier)
{
	if (Sky)
	{
		if (!FMath::IsNearlyEqual(Sky->IndirectLightingIntensity, Air.SkyIndirect, 0.005f))
		{
			Sky->SetIndirectLightingIntensity(Air.SkyIndirect);
		}
		if (!FMath::IsNearlyEqual(Sky->VolumetricScatteringIntensity, Air.SkyVolumetric, 0.005f))
		{
			Sky->SetVolumetricScatteringIntensity(Air.SkyVolumetric);
		}
		// Despite its name, the engine flag means "solid LowerHemisphereColor". Without it the sky below the horizon
		// lights every soffit blue.
		if (!Sky->bLowerHemisphereIsBlack)
		{
			Sky->bLowerHemisphereIsBlack = true;
			Sky->MarkRenderStateDirty();
		}
		const FLinearColor Lower = bLowTier ? AirColor(Air.LowBounce) : FLinearColor::Black;
		if (!Sky->LowerHemisphereColor.Equals(Lower, 1e-3f))
		{
			Sky->SetLowerHemisphereColor(Lower);
		}
	}
	if (Atmosphere)
	{
		if (!FMath::IsNearlyEqual(Atmosphere->AerialPespectiveViewDistanceScale, Air.AerialScale, 0.01f))
		{
			Atmosphere->SetAerialPespectiveViewDistanceScale(Air.AerialScale);
		}
		if (!FMath::IsNearlyEqual(Atmosphere->MieScatteringScale, Air.MieScale, 1e-4f))
		{
			Atmosphere->SetMieScatteringScale(Air.MieScale);
		}
	}
}

void ApplyAirToExposure(APostProcessVolume* Volume, const FMurimAirState& Air)
{
	if (!Volume)
	{
		return;
	}
	// Plain settings read by the next view. Nothing here dirties render state.
	FPostProcessSettings& S = Volume->Settings;
	S.bOverride_AutoExposureMinBrightness = true;
	S.AutoExposureMinBrightness = Air.EvMin;
	S.bOverride_AutoExposureMaxBrightness = true;
	S.AutoExposureMaxBrightness = Air.EvMax;
	S.bOverride_AutoExposureBias = true;
	S.AutoExposureBias = Air.EvBias;
	S.bOverride_FilmToe = true;
	S.FilmToe = Air.FilmToe;
	S.bOverride_LumenSkylightLeaking = true;
	S.LumenSkylightLeaking = Air.SkyLeak;
	S.bOverride_LocalExposureShadowContrastScale = true;
	S.LocalExposureShadowContrastScale = Air.LocalShadow;
	S.bOverride_LocalExposureHighlightContrastScale = true;
	S.LocalExposureHighlightContrastScale = Air.LocalHighlight;
	S.bOverride_ColorSaturation = true;
	S.ColorSaturation = FVector4(1.0, 1.0, 1.0, Air.Saturation);
	// The fourth component multiplies RGB for gain and adds to RGB for offset.
	S.bOverride_ColorGainShadows = true;
	S.ColorGainShadows = FVector4(Air.ShadowGain[0], Air.ShadowGain[1], Air.ShadowGain[2], 1.0);
	S.bOverride_ColorOffsetShadows = true;
	S.ColorOffsetShadows = FVector4(Air.ShadowLift[0], Air.ShadowLift[1], Air.ShadowLift[2], 0.0);
	// Keep slow movement unchanged. During a fast turn the old 2% cap joined the
	// staves and window lattice into a dark band. The cap is a percentage of view width.
	S.bOverride_MotionBlurMax = true;
	S.MotionBlurMax = 0.45f;
	S.bOverride_BloomIntensity = true;
	S.BloomIntensity = Air.Bloom;
}

void ApplyAirToHeightFog(UExponentialHeightFogComponent& Fog, const FMurimAirState& Air, const FFogTolerances& Tol)
{
	if (!FMath::IsNearlyEqual(Fog.FogDensity, Air.FogDensity, Tol.Dens))
	{
		Fog.SetFogDensity(Air.FogDensity);
	}
	if (!FMath::IsNearlyEqual(Fog.FogHeightFalloff, Air.FogFalloff, Tol.Falloff))
	{
		Fog.SetFogHeightFalloff(Air.FogFalloff);
	}
	if (!FMath::IsNearlyEqual(Fog.StartDistance, Air.FogStartCm, Tol.Dist))
	{
		Fog.SetStartDistance(Air.FogStartCm);
	}
	if (!FMath::IsNearlyEqual(Fog.FogMaxOpacity, Air.FogMaxOpacity, Tol.Scalar))
	{
		Fog.SetFogMaxOpacity(Air.FogMaxOpacity);
	}
	const FLinearColor FogCol = AirColor(Air.FogColor);
	if (!Fog.FogInscatteringLuminance.Equals(FogCol, Tol.Color))
	{
		Fog.SetFogInscatteringColor(FogCol);
	}
	const FLinearColor SkyShare(Air.FogSkyShare, Air.FogSkyShare, Air.FogSkyShare, 1.0f);
	if (!Fog.SkyAtmosphereAmbientContributionColorScale.Equals(SkyShare, Tol.Scalar))
	{
		Fog.SetSkyAtmosphereAmbientContributionColorScale(SkyShare);
	}
}

void ApplyAirToVolumetricFog(UExponentialHeightFogComponent& Fog, const FMurimAirState& Air, const FFogTolerances& Tol)
{
	const FLinearColor SunCol = AirColor(Air.FogSunColor);
	if (!Fog.DirectionalInscatteringLuminance.Equals(SunCol, Tol.Color))
	{
		Fog.SetDirectionalInscatteringColor(SunCol);
	}
	if (!FMath::IsNearlyEqual(Fog.DirectionalInscatteringExponent, Air.FogSunExponent, Tol.Scalar))
	{
		Fog.SetDirectionalInscatteringExponent(Air.FogSunExponent);
	}
	if (!FMath::IsNearlyEqual(Fog.DirectionalInscatteringStartDistance, Air.FogSunStartCm, Tol.Dist))
	{
		Fog.SetDirectionalInscatteringStartDistance(Air.FogSunStartCm);
	}
	if (!FMath::IsNearlyEqual(Fog.VolumetricFogExtinctionScale, Air.VolumeExtinction, Tol.Scalar))
	{
		Fog.SetVolumetricFogExtinctionScale(Air.VolumeExtinction);
	}
	if (!FMath::IsNearlyEqual(Fog.VolumetricFogStartDistance, Air.VolumeStartCm, Tol.Dist))
	{
		Fog.SetVolumetricFogStartDistance(Air.VolumeStartCm);
	}
	if (!FMath::IsNearlyEqual(Fog.VolumetricFogDistance, Air.VolumeDistanceCm, Tol.Dist))
	{
		Fog.SetVolumetricFogDistance(Air.VolumeDistanceCm);
	}
	const FColor VolAlbedo = AirColor(Air.VolumeAlbedo).ToFColor(true);
	if (Fog.VolumetricFogAlbedo != VolAlbedo)
	{
		Fog.SetVolumetricFogAlbedo(VolAlbedo);
	}
}

void ApplyAirToSecondFog(UExponentialHeightFogComponent& Fog, const FMurimAirState& Air, const FFogTolerances& Tol)
{
	const FExponentialHeightFogData& Low = Fog.SecondFogData;
	if (!FMath::IsNearlyEqual(Low.FogDensity, Air.LowFogDensity, Tol.Dens) ||
	    !FMath::IsNearlyEqual(Low.FogHeightFalloff, Air.LowFogFalloff, Tol.Falloff) ||
	    !FMath::IsNearlyEqual(Low.FogHeightOffset, Air.LowFogTopCm, Tol.Dist))
	{
		FExponentialHeightFogData Next;
		Next.FogDensity = Air.LowFogDensity;
		Next.FogHeightFalloff = Air.LowFogFalloff;
		Next.FogHeightOffset = Air.LowFogTopCm;
		Fog.SetSecondFogData(Next);
	}
}

void ApplyAirToFog(UExponentialHeightFogComponent* Fog, const FMurimAirState& Air, bool bForceImmediate)
{
	if (!Fog)
	{
		return;
	}
	const FFogTolerances Tol = MakeFogTolerances(bForceImmediate);
	ApplyAirToHeightFog(*Fog, Air, Tol);
	ApplyAirToVolumetricFog(*Fog, Air, Tol);
	ApplyAirToSecondFog(*Fog, Air, Tol);
}

const FName& GetVfxSceneTag(int32 SlotIdx)
{
	static const FName* const VfxTags[8] = {
	    &MurimSceneTags::ValleyMistVfx,   &MurimSceneTags::RainVfx,          &MurimSceneTags::SnowVfx,
	    &MurimSceneTags::AutumnLeavesVfx, &MurimSceneTags::BlossomPetalsVfx, &MurimSceneTags::SunlitMotesVfx,
	    &MurimSceneTags::FirefliesVfx,    &MurimSceneTags::WindGustVfx,
	};
	return *VfxTags[SlotIdx];
}

float GetVfxSpawnRateForSlot(int32 SlotIdx, const FMurimMpcParameterSnapshot& Mpc)
{
	switch (SlotIdx)
	{
	case 0:
		return ComputeCombinedValleyMistRate(Mpc);
	case 1:
		return Mpc.RainIntensity;
	case 2:
		return Mpc.SnowIntensity;
	case 3:
		return (FMath::RoundToInt(Mpc.SeasonIndex) == static_cast<int32>(EMurimSeason::Autumn))
		           ? Mpc.AutumnLeafFallActive
				   : 0.0f;
	case 4:
		return Mpc.BlossomPetalWeight;
	case 5:
		return Mpc.SunlitMoteWeight;
	case 6:
		return Mpc.FireflyWeight;
	default:
		return Mpc.WindGustStrength;
	}
}

void UpdateCanopyShaftsTransform(AActor* CanopyActor, const FMurimVec3& RawSunDir, bool bShowShafts,
                                 bool bForceImmediate = false)
{
	if (!CanopyActor)
	{
		return;
	}
	const bool bShouldHide = !bShowShafts;
	if (CanopyActor->IsHidden() != bShouldHide)
	{
		CanopyActor->SetActorHiddenInGame(bShouldHide);
	}
	const FVector SunDir = ToSafeNormalVector(RawSunDir);
	const FRotator TargetShaftRot = (-SunDir).Rotation();
	const float RotTolDeg = bForceImmediate ? 0.02f : 0.5f;
	if (!CanopyActor->GetActorRotation().Equals(TargetShaftRot, RotTolDeg))
	{
		CanopyActor->SetActorRotation(TargetShaftRot);
	}
}

UMaterialParameterCollection* LoadParameterCollectionIfPresent(const TCHAR* ObjectPath)
{
	const TSoftObjectPtr<UMaterialParameterCollection> SoftMpc{FSoftObjectPath(ObjectPath)};
	if (UMaterialParameterCollection* Existing = SoftMpc.Get())
	{
		return Existing;
	}
	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
	return FPackageName::DoesPackageExist(PackageName) ? SoftMpc.LoadSynchronous() : nullptr;
}

bool IsFoliageCrownMaterialName(FName MatName)
{
	static const FName GrassBladeName(TEXT("MI_Grass_Blade"));
	static const FName ReedName(TEXT("MI_Reed"));
	if (MatName == GrassBladeName || MatName == ReedName)
	{
		return true;
	}
	TCHAR Buf[FName::StringBufferSize];
	const uint32 Len = MatName.ToString(Buf);
	return Len >= 8 && FCString::Strncmp(Buf, TEXT("MI_Leaf_"), 8) == 0;
}

UNiagaraComponent* GetNiagaraComponentFast(AActor* Actor)
{
	if (ANiagaraActor* NiagaraActor = Cast<ANiagaraActor>(Actor))
	{
		return NiagaraActor->GetNiagaraComponent();
	}
	return Actor ? Actor->FindComponentByClass<UNiagaraComponent>() : nullptr;
}

void BuildShelterGridAndBoxes(const TArray<FMurimBuildingShelterSpec>& InShelters, FMurimShelterGrid& OutGrid,
                              TArray<FVector4f>& OutRoofBoxes)
{
	OutRoofBoxes.Reset();
	OutGrid.Reset();
	if (InShelters.IsEmpty())
	{
		return;
	}

	TArray<FMurimBuildingShelterSpec> SortedShelters = InShelters;
	SortedShelters.Sort([](const FMurimBuildingShelterSpec& A, const FMurimBuildingShelterSpec& B)
	                    { return A.Id < B.Id; });

	TArray<FMurimCoverBox> CoverBoxes;
	CoverBoxes.Reserve(FMath::Min(SortedShelters.Num(), MurimConfigLimits::MaxCoverBoxes));
	for (const FMurimBuildingShelterSpec& B : SortedShelters)
	{
		if (CoverBoxes.Num() >= MurimConfigLimits::MaxCoverBoxes)
		{
			break;
		}
		CoverBoxes.Add(FMurimCoverBox{static_cast<double>(B.MinXCm), static_cast<double>(B.MinYCm),
		                              static_cast<double>(B.FloorZCm), static_cast<double>(B.MaxXCm),
		                              static_cast<double>(B.MaxYCm), static_cast<double>(B.RoofZCm)});
	}

	FString GridError;
	if (!OutGrid.Build(CoverBoxes, GridError))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("ShelterGrid build rejected: %s"), *GridError);
		return;
	}

	OutRoofBoxes.SetNumZeroed(CoverBoxes.Num() * 2);
	for (int32 Idx = 0; Idx < CoverBoxes.Num(); ++Idx)
	{
		const FMurimCoverBox& B = CoverBoxes[Idx];
		OutRoofBoxes[Idx * 2] = FVector4f(static_cast<float>(B.MinXCm), static_cast<float>(B.MinYCm),
		                                  static_cast<float>(B.MaxXCm), static_cast<float>(B.MaxYCm));
		OutRoofBoxes[Idx * 2 + 1] =
		    FVector4f(static_cast<float>(B.FloorZCm), static_cast<float>(B.RoofZCm), 0.0f, 0.0f);
	}
}

void LoadCrossingsAtmosphereProfile(FMurimAtmosphereProfile& OutProfile)
{
	FString ProfileError;
	if (!FMurimAtmosphereProfile::LoadFromFile(UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::Atmosphere),
	                                           OutProfile, ProfileError))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("City atmosphere rejected (%s). Using the shared lighting drivers."),
		       *ProfileError);
	}
}

void LoadOpenAirBuildingIds(TSet<FString>& OutBuildingIds, const FString& OverrideFullPath = FString())
{
	OutBuildingIds.Reset();
	TArray<FMurimCrossingsLot> Lots;
	UMurimConfigFileLoader::LoadCrossingsLots(Lots, OverrideFullPath);
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		if (Lot.bOpenAir)
		{
			OutBuildingIds.Add(Lot.Id);
		}
	}
}

void ApplyUrbanLight(ULightComponent& LightComp, float TargetIntensity, bool bLit, bool bWantShadow)
{
	if (!FMath::IsNearlyEqual(LightComp.Intensity, TargetIntensity, 1e-3f))
	{
		LightComp.SetIntensity(TargetIntensity);
	}
	if (LightComp.IsVisible() != bLit)
	{
		LightComp.SetVisibility(bLit);
	}
	if (static_cast<bool>(LightComp.CastShadows) != bWantShadow)
	{
		LightComp.SetCastShadows(bWantShadow);
	}
}

void ApplyLowTierFillLight(ULightComponent& LightComp, float BaseIntensity, bool bShow)
{
	if (LightComp.IsVisible() != bShow)
	{
		LightComp.SetVisibility(bShow);
	}
	if (bShow && !FMath::IsNearlyEqual(LightComp.Intensity, BaseIntensity, 1e-3f))
	{
		LightComp.SetIntensity(BaseIntensity);
	}
}

/** Starts or stops emission to match the spawn rate. A stopped clock leaves the system as it is. */
void SyncVfxActivation(UNiagaraComponent& Comp, float SpawnRateScale, float SimSpeed)
{
	if (SimSpeed <= 0.0f)
	{
		return;
	}
	const bool bWantActive = SpawnRateScale > 0.001f;
	if (bWantActive && !Comp.IsActive())
	{
		Comp.Activate(false);
	}
	else if (!bWantActive && Comp.IsActive())
	{
		Comp.Deactivate();
	}
}

double GetEffectiveVfxDrawDistanceScale()
{
	const FCachedSystemScalabilityCVars& Scalability = GetCachedScalabilityCVars();
	const double FovMaxScale = FMath::Max(static_cast<double>(Scalability.CalculateFieldOfViewDistanceScale(1.0f)),
	                                      static_cast<double>(Scalability.CalculateFieldOfViewDistanceScale(179.0f)));
	return FMath::Max(1.0, static_cast<double>(Scalability.ViewDistanceScale) * FMath::Max(1.0, FovMaxScale));
}

double GetEffectiveLightDrawDistanceScale()
{
	static IConsoleVariable* const LightScaleVar =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.LightMaxDrawDistanceScale"));
	return LightScaleVar ? FMath::Max(0.1, static_cast<double>(LightScaleVar->GetFloat())) : 1.0;
}

bool ShouldCullVfxByDistance(const UNiagaraComponent& Comp, const FVector& CamPosCm, bool bHasCamPos, bool bWasCulled,
                             double ViewDistScale)
{
	if (!bHasCamPos || Comp.LDMaxDrawDistance <= 0.0f)
	{
		return false;
	}
	constexpr double WakeMarginCm = 1500.0;
	constexpr double SleepMarginCm = 2000.0;
	const double BoundsRadiusCm = static_cast<double>(Comp.Bounds.SphereRadius);
	const double CutoffCm = static_cast<double>(Comp.LDMaxDrawDistance) * ViewDistScale + BoundsRadiusCm +
	                        (bWasCulled ? WakeMarginCm : SleepMarginCm);
	return FVector::DistSquared(Comp.GetComponentLocation(), CamPosCm) > CutoffCm * CutoffCm;
}

void ApplyVfxDistanceActivation(UNiagaraComponent& Comp, bool bCulled, float SpawnRateScale, float SimSpeed)
{
	if (SimSpeed <= 0.0f)
	{
		return;
	}
	if (bCulled)
	{
		if (Comp.IsActive())
		{
			Comp.DeactivateImmediate();
		}
		return;
	}
	SyncVfxActivation(Comp, SpawnRateScale, SimSpeed);
}

float ComputeFloaterSpawnRate(EMurimSeason Season, float Wind)
{
	// BF-06: suppress autumn-tinted water leaf floaters in Winter and Spring so orange leaves never float on Spring
	// water.
	if (Season == EMurimSeason::Winter || Season == EMurimSeason::Spring)
	{
		return 0.0f;
	}
	const float CalmRate = (Season == EMurimSeason::Summer) ? 0.35f : 0.65f;
	return FMath::Clamp(CalmRate + 0.35f * Wind, 0.0f, 1.0f);
}

} // namespace

bool UMurimTimeWeatherSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimTimeWeatherSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	RefreshShuangjinCityWorldFlag();

	UMurimConfigFileLoader::LoadClockConfig(ClockConfig);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherConfig);
	UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(DistrictsConfig);
	UMurimConfigFileLoader::LoadShuangjinBoundsConfig(BoundsConfig);
	UMurimConfigFileLoader::LoadShuangjinMotionConfig(MotionConfig);
	ShelterBoundsMinMaxCm = FVector4f(
	    static_cast<float>(BoundsConfig.ShelterBoundsMinXCm), static_cast<float>(BoundsConfig.ShelterBoundsMinYCm),
	    static_cast<float>(BoundsConfig.ShelterBoundsMaxXCm), static_cast<float>(BoundsConfig.ShelterBoundsMaxYCm));
	if (GIsAutomationTesting)
	{
		LoadAndBuildShelterDataSync();
	}
	else
	{
		OpenAirBuildingIds.Reset();
		bShelterDataReady = false;
	}
	AtmosphereProfile = FMurimAtmosphereProfile{};
	if (ShouldLoadCrossingsOpenAirIds())
	{
		LoadCrossingsAtmosphereProfile(AtmosphereProfile);
	}

	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
	ClockModel.Configure(ClockConfig);
	WeatherModel.Configure(WeatherConfig, ActiveWorldSeed);
	DistrictModel.Configure(DistrictsConfig);
	MotionModel.Configure(MotionConfig);

	CachedMpcAsset = LoadParameterCollectionIfPresent(MurimAssetPaths::MpcWorldState);
	CachedSJMotionMpcAsset = LoadParameterCollectionIfPresent(MurimAssetPaths::MpcSJMotion);

	FocusDeactivatedHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
	    this, &UMurimTimeWeatherSubsystem::HandleApplicationDeactivated);

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		SettingsChangedHandle = Settings->OnGraphicsSettingsChanged().AddUObject(
		    this, &UMurimTimeWeatherSubsystem::HandleUserSettingsChanged);
	}
	LevelAddedHandle =
	    FWorldDelegates::LevelAddedToWorld.AddUObject(this, &UMurimTimeWeatherSubsystem::HandleLevelAddedToWorld);

	ConfigureTitleScreenModels();
	BuildMpcSnapshot();
}

void UMurimTimeWeatherSubsystem::HandleUserSettingsChanged()
{
	if (!bWorldBindingsResolved || bDeferInitialOutputPush)
	{
		return;
	}
	bHasCheckedCameraShelter = false;
	bHasVfxCullCamPos = false;
	bHasLightCullCamPos = false;
	UpdateCameraShelterAndDistrict();
	UpdateLightingAndVfx(true);
}

bool UMurimTimeWeatherSubsystem::ShouldLoadCrossingsOpenAirIds() const
{
	return UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings && bCachedIsShuangjinCityWorld;
}

void UMurimTimeWeatherSubsystem::LoadAndBuildShelterDataSync()
{
	bLoadedBuildingsFromDisk =
	    UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BuildingShelters, ShelterBoundsMinMaxCm);
	BuildShelterRoofBoxesArray();
	if (ShouldLoadCrossingsOpenAirIds())
	{
		LoadOpenAirBuildingIds(OpenAirBuildingIds);
	}
	else
	{
		OpenAirBuildingIds.Reset();
	}
	bShelterDataReady = true;
}

void UMurimTimeWeatherSubsystem::BeginAsyncShelterGridPreload()
{
	if (GIsAutomationTesting)
	{
		return;
	}
	DispatchAsyncShelterGridPreload();
}

void UMurimTimeWeatherSubsystem::DispatchAsyncShelterGridPreload()
{
	if (bShelterDataReady || PendingShelterBuild.IsValid())
	{
		return;
	}
	const FString BuildingsPath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::ShuangjinBuildings);
	const bool bLoadOpenAir = ShouldLoadCrossingsOpenAirIds();
	PendingShelterBuild = Async(
	    EAsyncExecution::ThreadPool,
	    [BuildingsPath, bLoadOpenAir]() -> FAsyncShelterBuildResult
	    {
		    FAsyncShelterBuildResult Out;
		    Out.bLoadedFromDisk = UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(
		        Out.BuildingShelters, Out.ShelterBoundsMinMaxCm, BuildingsPath);
		    BuildShelterGridAndBoxes(Out.BuildingShelters, Out.ShelterGrid, Out.ShelterRoofBoxArray);
		    if (bLoadOpenAir)
		    {
			    LoadOpenAirBuildingIds(Out.OpenAirBuildingIds, BuildingsPath);
		    }
		    return Out;
	    });
}

void UMurimTimeWeatherSubsystem::TryPopulateSheltersFromFallbackActor()
{
	if (bLoadedBuildingsFromDisk && ShelterGrid.IsValidCompleteGrid())
	{
		return;
	}
	if (const AMurimCityFallbackDataActor* FallbackActor = CachedFallbackDataActor.Get())
	{
		FallbackActor->ExtractBuildingShelters(BuildingShelters);
		BuildShelterRoofBoxesArray();
	}
}

void UMurimTimeWeatherSubsystem::EnsureShelterDataReady()
{
	if (bShelterDataReady)
	{
		return;
	}
	const FVector4f PrevBounds = ShelterBoundsMinMaxCm;
	if (PendingShelterBuild.IsValid())
	{
		FAsyncShelterBuildResult Built = PendingShelterBuild.Consume();
		BuildingShelters = MoveTemp(Built.BuildingShelters);
		ShelterBoundsMinMaxCm = Built.ShelterBoundsMinMaxCm;
		ShelterGrid = MoveTemp(Built.ShelterGrid);
		ShelterRoofBoxArray = MoveTemp(Built.ShelterRoofBoxArray);
		OpenAirBuildingIds = MoveTemp(Built.OpenAirBuildingIds);
		bLoadedBuildingsFromDisk = Built.bLoadedFromDisk;
		bShelterDataReady = true;
	}
	else
	{
		LoadAndBuildShelterDataSync();
	}
	TryPopulateSheltersFromFallbackActor();
	if (ShelterBoundsMinMaxCm != PrevBounds && CachedMpcInstance)
	{
		BuildMpcSnapshot();
		PushSnapshotToMpc();
	}
}

void UMurimTimeWeatherSubsystem::BuildShelterRoofBoxesArray()
{
	BuildShelterGridAndBoxes(BuildingShelters, ShelterGrid, ShelterRoofBoxArray);
}

#if !UE_BUILD_SHIPPING
bool UMurimTimeWeatherSubsystem::ReloadShelterDataFromPathForTest(const FString& OverrideFullPath)
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	BuildingShelters.Reset();
	bLoadedBuildingsFromDisk =
	    UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BuildingShelters, ShelterBoundsMinMaxCm, OverrideFullPath);
	BuildShelterRoofBoxesArray();
	bShelterDataReady = true;
	return CanActivateCityShelterGrid();
}
#endif

void UMurimTimeWeatherSubsystem::ResetCachedSceneBindings(bool bResetDirtyCounter)
{
	CachedCanopyShaftsActor.Reset();
	CachedFallbackDataActor.Reset();
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		CachedVfxComps[Idx].Reset();
		CachedVfxState[Idx] = FVfxPushCache{};
		bVfxShelterPushed[Idx] = false;
	}
	CachedFlameVfxComps.Reset();
	CachedLocalVfxComps.Reset();
	CachedShelterVolumes.Reset();
	CachedShelterVolumeKeys.Reset();
	CachedLocalFogVolumes.Reset();
	CachedUrbanLights.Reset();
	ShadowUrbanLightIndices.Reset();
	CachedLowTierFillLights.Reset();
	BoundLightKeys.Reset();
	CachedFairWeatherProps.Reset();
	BoundFairWeatherKeys.Reset();
	bFairWeatherPropsOut = true;
	CachedFoliageCrownComps.Reset();
	CachedFoliageCrownKeys.Reset();
	CachedBerths.Reset();
	CachedBerthKeys.Reset();
	ActiveShadowCastingUrbanLights = 0;
	DuskShadowWakeCursor = 0;
	bHasVfxCullCamPos = false;
	LastVfxViewDistScale = -1.0;
	bHasLightCullCamPos = false;
	LastLightCullDistScale = -1.0;
	LampShadowCursor = 0;
	LampShadowWaveProgress = 0;
	bRoomLampIndexDirty = true;
	bHasLastBerthCamLoc = false;
	CachedLocalFogState = FLocalFogCacheState{};
	bHasPushedMotionConfigToMpc = false;
	bHasCheckedCameraShelter = false;
	bHasVfxTrackPose = false;
	bHasAppliedUrbanLighting = false;
	bHasAppliedFlameVfx = false;
	bHasAppliedLocalVfx = false;
	if (bResetDirtyCounter)
	{
		LocalFogDirtyUpdateCount = 0;
		LocalVfxArrayUploadCount = 0;
		LampShadowRefreshCount = 0;
	}
}

void UMurimTimeWeatherSubsystem::Deinitialize()
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	bShelterDataReady = false;
	OpenAirBuildingIds.Reset();
	UseCityTranslucencyGrid(false);
	UseCitySkyOcclusion(false);
	UseCityShadows(false);
	FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(FocusDeactivatedHandle);
	FocusDeactivatedHandle.Reset();
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->OnGraphicsSettingsChanged().Remove(SettingsChangedHandle);
	}
	SettingsChangedHandle.Reset();
	FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
	LevelAddedHandle.Reset();

	CachedMpcInstance = nullptr;
	CachedMpcAsset = nullptr;
	CachedSJMotionMpcInstance = nullptr;
	CachedSJMotionMpcAsset = nullptr;
	bCachedIsShuangjinCityWorld = false;
	bHasPushedMpcSnapshot = false;
	bOutputsUpToDate = false;
	bWorldBindingsResolved = false;
	bDeferInitialOutputPush = false;
	bInitialSkyCaptured = false;
	CachedSunLight.Reset();
	CachedMoonLight.Reset();
	CachedSkyLight.Reset();
	CachedPostProcessVolume.Reset();
	CachedHeightFog.Reset();
	CachedSkyAtmosphere.Reset();
	CachedGameMode.Reset();
	CachedDoorRegistry.Reset();
	CachedGhostCamera.Reset();
	ResetCachedSceneBindings(true);

	Super::Deinitialize();
}

void UMurimTimeWeatherSubsystem::CaptureInitialSkyLightIfNeeded()
{
	if (bInitialSkyCaptured)
	{
		return;
	}
	bInitialSkyCaptured = true;
	if (ASkyLight* SkyLight = CachedSkyLight.Get())
	{
		if (USkyLightComponent* SkyComp = SkyLight->GetLightComponent();
		    SkyComp && !SkyComp->IsRealTimeCaptureEnabled())
		{
			SkyComp->RecaptureSky();
		}
	}
}

void UMurimTimeWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ResolveWorldBindings();
	const AMurimGameMode* GM = CachedGameMode.Get();
	if (GM && !GM->HasActorBegunPlay())
	{
		// AMurimGameMode::BeginPlay() immediately runs ValidateAndApplyOnLaunch() then ReturnToTitle() ->
		// EnterTitleScreen(); defer pushing outputs so boot executes a single authoritative lighting/VFX pass.
		bDeferInitialOutputPush = true;
		return;
	}
	bDeferInitialOutputPush = false;
	RefreshSnapshotsAndOutputs(true);
	SyncWorldPauseState();
	CaptureInitialSkyLightIfNeeded();
}

void UMurimTimeWeatherSubsystem::BindSingleWorldActor(AActor* Actor)
{
	if (!Actor)
	{
		return;
	}
	if (AMurimBerthActor* Berth = Cast<AMurimBerthActor>(Actor))
	{
		RegisterBerthActor(Berth);
	}
	else if (AMurimCityFallbackDataActor* FallbackActor = Cast<AMurimCityFallbackDataActor>(Actor))
	{
		CachedFallbackDataActor = FallbackActor;
		if (bShelterDataReady && (!bLoadedBuildingsFromDisk || !ShelterGrid.IsValidCompleteGrid()))
		{
			FallbackActor->ExtractBuildingShelters(BuildingShelters);
			BuildShelterRoofBoxesArray();
		}
	}
	BindWorldActor(Actor);
}

void UMurimTimeWeatherSubsystem::HandleLevelAddedToWorld(ULevel* Level, UWorld* World)
{
	if (!Level || World != GetWorld() || !bWorldBindingsResolved)
	{
		return;
	}
	FStreamedLevelCounts Before;
	Before.UrbanLights = CachedUrbanLights.Num();
	Before.LowFills = CachedLowTierFillLights.Num();
	Before.FairProps = CachedFairWeatherProps.Num();
	Before.Flames = CachedFlameVfxComps.Num();
	Before.LocalVfx = CachedLocalVfxComps.Num();
	Before.LocalFogs = CachedLocalFogVolumes.Num();
	Before.Shelters = CachedShelterVolumes.Num();
	Before.FoliageCrowns = CachedFoliageCrownComps.Num();
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		Before.WeatherComps[Idx] = CachedVfxComps[Idx].Get();
	}

	for (AActor* Actor : Level->Actors)
	{
		if (IsValid(Actor))
		{
			BindSingleWorldActor(Actor);
		}
	}
	ApplyStreamedLevelState(Before);
}

void UMurimTimeWeatherSubsystem::SyncStreamedVisualActors(const FStreamedLevelCounts& Before, bool& bOutNeedRefresh)
{
	if (CachedFairWeatherProps.Num() > Before.FairProps && !bFairWeatherPropsOut)
	{
		for (int32 Idx = Before.FairProps; Idx < CachedFairWeatherProps.Num(); ++Idx)
		{
			if (AActor* Actor = CachedFairWeatherProps[Idx].Get())
			{
				Actor->SetActorHiddenInGame(true);
				Actor->SetActorEnableCollision(false);
			}
		}
	}
	if (CachedFoliageCrownComps.Num() > Before.FoliageCrowns && bCitySkyOcclusion)
	{
		for (int32 Idx = Before.FoliageCrowns; Idx < CachedFoliageCrownComps.Num(); ++Idx)
		{
			if (UInstancedStaticMeshComponent* Batch = CachedFoliageCrownComps[Idx].Get();
			    Batch && Batch->bAffectDistanceFieldLighting)
			{
				Batch->SetAffectDistanceFieldLighting(false);
				OpenCrowns.Add(Batch);
			}
		}
	}
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UNiagaraComponent* Comp = CachedVfxComps[Idx].Get();
		if (Comp && Comp != Before.WeatherComps[Idx])
		{
			bOutNeedRefresh = true;
			if (GIsAutomationTesting)
			{
				PushShelterRoofBoxesToVfx(Comp);
				bVfxShelterPushed[Idx] = true;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::ApplyStreamedLevelState(const FStreamedLevelCounts& Before)
{
	bool bNeedRefresh = false;
	SyncStreamedVisualActors(Before, bNeedRefresh);
	if (CachedShelterVolumes.Num() > Before.Shelters)
	{
		bRoomLampIndexDirty = true;
		bHasCheckedCameraShelter = false;
		bNeedRefresh = true;
	}
	if (CachedUrbanLights.Num() > Before.UrbanLights || CachedLowTierFillLights.Num() > Before.LowFills)
	{
		bRoomLampIndexDirty = true;
		bHasAppliedUrbanLighting = false;
		bHasLightCullCamPos = false;
		bNeedRefresh = true;
	}
	if (CachedFlameVfxComps.Num() > Before.Flames)
	{
		bHasAppliedFlameVfx = false;
		bHasVfxCullCamPos = false;
		bNeedRefresh = true;
	}
	if (CachedLocalVfxComps.Num() > Before.LocalVfx)
	{
		bHasAppliedLocalVfx = false;
		bHasVfxCullCamPos = false;
		bNeedRefresh = true;
		if (!bTitleScreenMode || GIsAutomationTesting)
		{
			ResolvePendingBankRunoffBindings();
		}
	}
	if (CachedLocalFogVolumes.Num() > Before.LocalFogs)
	{
		CachedLocalFogState.bValid = false;
		bNeedRefresh = true;
	}
	if (bNeedRefresh && !bDeferInitialOutputPush)
	{
		UpdateCameraShelterAndDistrict();
		UpdateLightingAndVfx(true);
	}
}

void UMurimTimeWeatherSubsystem::ResolveWorldBindings()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	RefreshShuangjinCityWorldFlag();

	if (CachedMpcAsset)
	{
		CachedMpcInstance = World->GetParameterCollectionInstance(CachedMpcAsset);
		bHasPushedMpcSnapshot = false;
	}
	if (CachedSJMotionMpcAsset)
	{
		CachedSJMotionMpcInstance = World->GetParameterCollectionInstance(CachedSJMotionMpcAsset);
	}
	bOutputsUpToDate = false;
	bWorldBindingsResolved = true;
	ResetCachedSceneBindings(false);

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		BindSingleWorldActor(*It);
	}

	CachedGameMode = World->GetAuthGameMode<AMurimGameMode>();
	CachedDoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
	if (!CachedGhostCamera.IsValid())
	{
		if (const AMurimGameMode* GM = CachedGameMode.Get())
		{
			CachedGhostCamera = GM->GetGhostCamera();
		}
	}

	if (GIsAutomationTesting)
	{
		for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
		{
			if (UNiagaraComponent* Comp = CachedVfxComps[Idx].Get())
			{
				PushShelterRoofBoxesToVfx(Comp);
				bVfxShelterPushed[Idx] = true;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::BindTaggedLightActor(AActor* Actor)
{
	ULightComponent* LightComp = Actor ? Actor->FindComponentByClass<ULightComponent>() : nullptr;
	if (!LightComp)
	{
		return;
	}
	const FObjectKey LightKey(LightComp);
	if (BoundLightKeys.Contains(LightKey))
	{
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::UrbanLight))
	{
		BoundLightKeys.Add(LightKey);
		FCachedLightEntry Entry;
		Entry.LightComp = LightComp;
		Entry.BaseIntensity = FMath::Max(LightComp->Intensity, 0.0f);
		Entry.MaxDrawDistanceCm = FMath::Max(LightComp->MaxDrawDistance, 0.0f);
		if (const ULocalLightComponent* LocalLight = Cast<ULocalLightComponent>(LightComp))
		{
			Entry.AttenuationRadiusCm = FMath::Max(LocalLight->AttenuationRadius, 0.0f);
		}
		if (LightComp->CastShadows && ActiveShadowCastingUrbanLights < MurimConfigLimits::MaxShadowCastingUrbanLights)
		{
			Entry.bAllowShadow = true;
			++ActiveShadowCastingUrbanLights;
		}
		else
		{
			Entry.bAllowShadow = false;
			LightComp->SetCastShadows(false);
		}
		const int32 LightIdx = CachedUrbanLights.Add(Entry);
		if (Entry.bAllowShadow)
		{
			ShadowUrbanLightIndices.Add(LightIdx);
		}
		bRoomLampIndexDirty = true;
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LowTierInteriorFill) &&
	    CachedLowTierFillLights.Num() < MurimConfigLimits::MaxLowTierInteriorFillLights)
	{
		BoundLightKeys.Add(LightKey);
		FCachedLightEntry Entry;
		Entry.LightComp = LightComp;
		Entry.BaseIntensity = FMath::Max(LightComp->Intensity, 0.0f);
		Entry.bAllowShadow = false;
		LightComp->SetCastShadows(false);
		CachedLowTierFillLights.Add(Entry);
	}
}

bool UMurimTimeWeatherSubsystem::TryBindTaggedEnvironmentActor(AActor* Actor)
{
	if (Actor->Tags.IsEmpty())
	{
		return false;
	}
	if (Actor->ActorHasTag(MurimSceneTags::SunLight))
	{
		CachedSunLight = Cast<ADirectionalLight>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::MoonLight))
	{
		CachedMoonLight = Cast<ADirectionalLight>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::HeightFog))
	{
		CachedHeightFog = Cast<AExponentialHeightFog>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::CanopyShafts))
	{
		CachedCanopyShaftsActor = Actor;
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return true;
	}
	return false;
}

bool UMurimTimeWeatherSubsystem::TryBindSceneEnvironmentActor(AActor* Actor)
{
	if (TryBindTaggedEnvironmentActor(Actor))
	{
		return true;
	}
	if (ASkyLight* SkyLight = Cast<ASkyLight>(Actor))
	{
		CachedSkyLight = SkyLight;
		return true;
	}
	if (ASkyAtmosphere* SkyAtmosphere = Cast<ASkyAtmosphere>(Actor))
	{
		CachedSkyAtmosphere = SkyAtmosphere->GetComponent();
		return true;
	}
	if (APostProcessVolume* Ppv = Cast<APostProcessVolume>(Actor))
	{
		if (Ppv->bUnbound && Ppv->bEnabled)
		{
			CachedPostProcessVolume = Ppv;
		}
		return true;
	}
	if (AMurimGhostCamera* GhostCam = Cast<AMurimGhostCamera>(Actor))
	{
		CachedGhostCamera = GhostCam;
		return true;
	}
	if (AMurimInteriorShelterVolume* ShelterVol = Cast<AMurimInteriorShelterVolume>(Actor))
	{
		RegisterShelterVolume(ShelterVol);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return true;
	}
	return false;
}

void UMurimTimeWeatherSubsystem::CollectFoliageCrownComponents(AActor* Actor)
{
	if (!Actor || Actor->IsA<ANiagaraActor>() || Actor->IsA<ALight>() || Actor->IsA<AMurimDoorActor>() ||
	    Actor->IsA<AMurimBerthActor>() || Actor->IsA<AMurimInteriorShelterVolume>())
	{
		return;
	}
	TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(Actor);
	for (UInstancedStaticMeshComponent* const Batch : Batches)
	{
		const FObjectKey BatchKey(Batch);
		if (!Batch || CachedFoliageCrownKeys.Contains(BatchKey))
		{
			continue;
		}
		for (int32 Slot = 0; Slot < Batch->GetNumMaterials(); ++Slot)
		{
			if (const UMaterialInterface* const Material = Batch->GetMaterial(Slot);
			    Material && IsFoliageCrownMaterialName(Material->GetFName()))
			{
				CachedFoliageCrownKeys.Add(BatchKey);
				CachedFoliageCrownComps.Add(Batch);
				break;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::BindWorldActor(AActor* Actor)
{
	if (!Actor || TryBindSceneEnvironmentActor(Actor))
	{
		return;
	}
	if (!Actor->Tags.IsEmpty())
	{
		if (Actor->ActorHasTag(MurimSceneTags::FairWeather))
		{
			const FObjectKey PropKey(Actor);
			if (!BoundFairWeatherKeys.Contains(PropKey))
			{
				BoundFairWeatherKeys.Add(PropKey);
				CachedFairWeatherProps.Add(Actor);
			}
			return;
		}
		if (Actor->ActorHasTag(MurimSceneTags::UrbanLight) || Actor->ActorHasTag(MurimSceneTags::LowTierInteriorFill))
		{
			BindTaggedLightActor(Actor);
			return;
		}
		if (Actor->ActorHasTag(MurimSceneTags::HearthFlameVfx) || Actor->ActorHasTag(MurimSceneTags::BeaconFlameVfx))
		{
			if (UNiagaraComponent* Comp = GetNiagaraComponentFast(Actor))
			{
				const bool bAlreadyAdded = CachedFlameVfxComps.ContainsByPredicate([Comp](const FFlameVfxEntry& Entry)
				                                                                   { return Entry.Comp.Get() == Comp; });
				if (!bAlreadyAdded)
				{
					FFlameVfxEntry Entry;
					Entry.Comp = Comp;
					Entry.bIsBeacon = Actor->ActorHasTag(MurimSceneTags::BeaconFlameVfx);
					CachedFlameVfxComps.Add(Entry);
				}
			}
			return;
		}
		for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
		{
			if (Actor->ActorHasTag(GetVfxSceneTag(Idx)))
			{
				CachedVfxComps[Idx] = GetNiagaraComponentFast(Actor);
				CachedVfxState[Idx] = FVfxPushCache{};
				bVfxShelterPushed[Idx] = false;
				return;
			}
		}
	}

	if (TryBindLocalVfxActor(Actor))
	{
		return;
	}
	CollectFoliageCrownComponents(Actor);
}

namespace
{
bool TryResolveLocalVfxKindCStr(const TCHAR* NameCStr, uint8& OutKindRaw)
{
	struct FKindMatch
	{
		const TCHAR* Token;
		uint8 KindRaw;
	};
	static constexpr FKindMatch Table[] = {
	    {TEXT("SJ_Floaters"), 0}, {TEXT("SJFloaters"), 0}, {TEXT("SJ_Chimney"), 1}, {TEXT("SJChimney"), 1},
	    {TEXT("SJ_Cooking"), 2},  {TEXT("SJCooking"), 2},  {TEXT("SJ_Incense"), 3}, {TEXT("SJIncense"), 3},
	    {TEXT("SJ_Dust"), 4},     {TEXT("SJDust"), 4},     {TEXT("SJ_Drip"), 5},    {TEXT("SJDrip"), 5},
	    {TEXT("SJ_Drain"), 6},    {TEXT("SJDrain"), 6},    {TEXT("SJ_Splash"), 7},  {TEXT("SJSplash"), 7},
	};
	for (const FKindMatch& Entry : Table)
	{
		if (FCString::Stristr(NameCStr, Entry.Token) != nullptr)
		{
			OutKindRaw = Entry.KindRaw;
			return true;
		}
	}
	return false;
}
} // namespace

bool UMurimTimeWeatherSubsystem::TryResolveLocalVfxKind(const FString& NameStr, ESJLocalVfxKind& OutKind)
{
	uint8 KindRaw = 0;
	if (TryResolveLocalVfxKindCStr(*NameStr, KindRaw))
	{
		OutKind = static_cast<ESJLocalVfxKind>(KindRaw);
		return true;
	}
	return false;
}

bool UMurimTimeWeatherSubsystem::TryResolveLocalVfxKindFromName(FName Name, ESJLocalVfxKind& OutKind)
{
	TCHAR Buf[FName::StringBufferSize];
	Name.ToString(Buf);
	uint8 KindRaw = 0;
	if (TryResolveLocalVfxKindCStr(Buf, KindRaw))
	{
		OutKind = static_cast<ESJLocalVfxKind>(KindRaw);
		return true;
	}
	return false;
}

void UMurimTimeWeatherSubsystem::TightenLocalVfxBounds(UNiagaraComponent& Comp, ESJLocalVfxKind Kind)
{
	if (const UNiagaraSystem* Asset = Comp.GetAsset(); Asset && Asset->GetFName().ToString().Contains(TEXT("BankRunoff")))
	{
		return;
	}
	const TArray<FVector> Locations =
	    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(&Comp, MurimNiagaraParams::SourceLocations);
	if (Locations.IsEmpty())
	{
		return;
	}
	const TArray<FVector> Extents =
	    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector(&Comp, MurimNiagaraParams::SourceExtents);
	const FVector Origin = Comp.GetComponentLocation();
	FBox LocalBox(ForceInit);
	for (int32 Idx = 0; Idx < Locations.Num(); ++Idx)
	{
		const FVector Half = Extents.IsValidIndex(Idx) ? Extents[Idx].GetAbs() : FVector(30.0);
		const FVector Rel = Locations[Idx] - Origin;
		LocalBox += (Rel - Half);
		LocalBox += (Rel + Half);
	}
	if (!LocalBox.IsValid)
	{
		return;
	}
	static constexpr double KindPads[][3] = {
	    {400.0, 400.0, 100.0}, // Floaters
	    {500.0, 500.0, 900.0}, // Chimney
	    {250.0, 250.0, 400.0}, // Cooking
	    {150.0, 150.0, 250.0}, // Incense
	    {200.0, 200.0, 200.0}, // Dust
	    {200.0, 200.0, 600.0}, // Drip
	    {300.0, 300.0, 400.0}, // Drain
	    {200.0, 200.0, 200.0}, // Splash
	};
	const int32 KindIdx = static_cast<int32>(Kind);
	const FVector Pad = (KindIdx >= 0 && KindIdx < static_cast<int32>(UE_ARRAY_COUNT(KindPads)))
	                        ? FVector(KindPads[KindIdx][0], KindPads[KindIdx][1], KindPads[KindIdx][2])
	                        : FVector(300.0, 300.0, 400.0);
	Comp.SetSystemFixedBounds(LocalBox.ExpandBy(Pad));
}

bool UMurimTimeWeatherSubsystem::TryBindLocalVfxActor(AActor* Actor)
{
	// Filter to ANiagaraActor in shipped maps (never scan 1,185 ISMCs on batch containers!), while allowing
	// test harnesses that attach UNiagaraComponent directly onto a SJ_*-tagged plain AActor.
	ESJLocalVfxKind MatchedKind = ESJLocalVfxKind::Floaters;
	auto MatchAnyTag = [&MatchedKind](const TArray<FName>& Tags) -> bool
	{
		for (const FName& Tag : Tags)
		{
			if (TryResolveLocalVfxKindFromName(Tag, MatchedKind))
			{
				return true;
			}
		}
		return false;
	};

	UNiagaraComponent* Comp = nullptr;
	bool bMatched = MatchAnyTag(Actor->Tags);
	if (ANiagaraActor* NiagaraActor = Cast<ANiagaraActor>(Actor))
	{
		Comp = NiagaraActor->GetNiagaraComponent();
		if (!bMatched && Comp && Comp->GetAsset())
		{
			bMatched = TryResolveLocalVfxKindFromName(Comp->GetAsset()->GetFName(), MatchedKind);
		}
	}
	else if (bMatched)
	{
		Comp = Actor->FindComponentByClass<UNiagaraComponent>();
	}
	if (!bMatched || !Comp)
	{
		return false;
	}
	const bool bAlreadyAdded = CachedLocalVfxComps.ContainsByPredicate([Comp](const FLocalVfxEntry& Entry)
	                                                                   { return Entry.Comp.Get() == Comp; });
	if (!bAlreadyAdded)
	{
		FLocalVfxEntry Entry;
		Entry.Comp = Comp;
		Entry.Kind = MatchedKind;
		if (AtmosphereProfile.bActive && MatchedKind == ESJLocalVfxKind::Drain &&
		    (!bTitleScreenMode || GIsAutomationTesting))
		{
			BindCrossingsBankRunoff(Comp);
			Entry.bBankRunoffChecked = true;
		}
		TightenLocalVfxBounds(*Comp, MatchedKind);
		CachedLocalVfxComps.Add(Entry);
	}
	return true;
}

void UMurimTimeWeatherSubsystem::ResolvePendingBankRunoffBindings()
{
	if (!AtmosphereProfile.bActive)
	{
		return;
	}
	for (FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		if (Entry.Kind == ESJLocalVfxKind::Drain && !Entry.bBankRunoffChecked)
		{
			Entry.bBankRunoffChecked = true;
			if (UNiagaraComponent* Comp = Entry.Comp.Get())
			{
				BindCrossingsBankRunoff(Comp);
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::PushShelterRoofBoxesToVfx(UNiagaraComponent* Comp)
{
	if (!Comp)
	{
		return;
	}
	EnsureShelterDataReady();
	if (!ShelterGrid.IsValidCompleteGrid() || ShelterRoofBoxArray.IsEmpty())
	{
		return;
	}
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayVector4(Comp, MurimNiagaraParams::ShelterRoofBoxes,
	                                                                  MakeArrayView(ShelterRoofBoxArray));
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterCells,
	                                                                ShelterGrid.GetCells());
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterIndices,
	                                                                ShelterGrid.GetIndices());
}

void UMurimTimeWeatherSubsystem::UploadBatchedLocalVfxSites(UNiagaraComponent* Comp, const TArray<FVector>& LocationsCm,
                                                            const TArray<FVector>& ExtentsCm)
{
	if (!Comp || LocationsCm.IsEmpty() || LocationsCm.Num() != ExtentsCm.Num())
	{
		return;
	}
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayPosition(Comp, MurimNiagaraParams::SourceLocations,
	                                                                   LocationsCm);
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayVector(Comp, MurimNiagaraParams::SourceExtents,
	                                                                 ExtentsCm);
	++LocalVfxArrayUploadCount;
}

int32 UMurimTimeWeatherSubsystem::GetTotalBatchedLocalVfxSiteCount() const
{
	int32 Total = 0;
	for (const FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		if (UNiagaraComponent* Comp = Entry.Comp.Get())
		{
			const int32 Count = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
			                        Comp, MurimNiagaraParams::SourceLocations)
			                        .Num();
			Total += FMath::Max(Count, 1);
		}
	}
	return Total;
}

void UMurimTimeWeatherSubsystem::StepMotionModelLive(float DeltaTime)
{
	const FMurimWorldEnvironmentSnapshot& EnvSnap = WeatherModel.GetSnapshot();
	FMurimMotionStepInput MotionInput;
	MotionInput.TotalTicks = static_cast<int64>(ClockModel.GetTotalTicks());
	MotionInput.SubTickAlpha = ClockModel.GetSubTickAlpha();
	MotionInput.LiveDeltaSec = static_cast<double>(DeltaTime);
	MotionInput.RainIntensity = EnvSnap.RainIntensity;
	MotionInput.WindGust = EnvSnap.WindGustStrength;
	MotionInput.bRainAllowedInSeason = (ClockModel.GetSeason() != EMurimSeason::Winter);
	MotionInput.bPaused = ClockModel.IsPaused();
	MotionModel.StepLive(MotionInput);
}

void UMurimTimeWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bTitleScreenMode)
	{
		return;
	}

	if (UMurimDoorRegistrySubsystem* DoorRegistry = ResolveDoorRegistryCached())
	{
		StepDoors(*DoorRegistry, DeltaTime);
	}

	UpdateCameraShelterAndDistrict();
	StepIndoorExposure(DeltaTime);
	UpdateUrbanLightDrawDistanceCulling(false);
	StepDuskShadowWake();
	StepLampShadowRefresh(DeltaTime);

	const uint64 TicksAdvanced = ClockModel.Step(static_cast<double>(DeltaTime));
	if (TicksAdvanced > 0 || !bOutputsUpToDate)
	{
		WeatherModel.Update(ClockModel, TicksAdvanced);
	}
	StepMotionModelLive(DeltaTime);

	if (!ClockModel.IsPaused())
	{
		StepRegisteredBerths();
		PushMotionSnapshotToMpc();
	}

	if (TicksAdvanced == 0 && bOutputsUpToDate)
	{
		if (!ClockModel.IsPaused())
		{
			UpdateFrustumTrackedVfxLocations();
			UpdateVfxDistanceCulling(false);
		}
		return;
	}

	RefreshTickOutputs(!bOutputsUpToDate);
	if (TicksAdvanced > 0)
	{
		TimeWeatherChangedDelegate.Broadcast();
	}
}

TStatId UMurimTimeWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimTimeWeatherSubsystem, STATGROUP_Tickables);
}

void UMurimTimeWeatherSubsystem::ResetPlaceAndView()
{
	DistrictModel.ResetToSessionStart();
	MotionModel.Reset();
	ActiveDistrict = DistrictModel.GetCurrentDistrict();
	LastCameraShelterAlpha = 0.0f;
	// The title does not tick, so an eye left adapted to a room would never recover.
	bCameraInsideBuilding = false;
	IndoorExposure01 = 0.0f;
	RoomLampLux = RoomLampLuxTarget = FLinearColor::Black;
	LampShadowEyeCm = FVector(UE_BIG_NUMBER);
	LampShadowAge = 0.0f;
	LampShadowRefreshes = 0;
	LampShadowCursor = 0;
	LampShadowWaveProgress = 0;
	bHasVfxCullCamPos = false;
	LastVfxViewDistScale = -1.0;
	bHasLightCullCamPos = false;
	LastLightCullDistScale = -1.0;
	bHasLastBerthCamLoc = false;
}

void UMurimTimeWeatherSubsystem::ConfigureTitleScreenModels()
{
	bTitleScreenMode = true;
	bMenuOpen = false;
	bPausedBeforeMenu = false;
	ClockModel.ConfigureForTitleScreen();
	WeatherModel.ConfigureForTitleScreen(ClockModel);
	ResetPlaceAndView();
}

void UMurimTimeWeatherSubsystem::EnterTitleScreen()
{
	ConfigureTitleScreenModels();
	bDeferInitialOutputPush = false;
	if (bWorldBindingsResolved)
	{
		RefreshSnapshotsAndOutputs(true);
		SyncWorldPauseState();
		CaptureInitialSkyLightIfNeeded();
	}
	else
	{
		BuildMpcSnapshot();
	}
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::StartNewSession(uint64 WorldSeedOverride)
{
	bTitleScreenMode = false;
	bDeferInitialOutputPush = false;
	bMenuOpen = false;
	bPausedBeforeMenu = false;

	EnsureShelterDataReady();
	ResolvePendingBankRunoffBindings();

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
	WeatherModel.ResetToSessionStart(ActiveWorldSeed, ClockModel.GetNormalizedTimeOfDay());
	ResetPlaceAndView();
	RefreshSnapshotsAndOutputs();
	SyncWorldPauseState();
	CaptureInitialSkyLightIfNeeded();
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
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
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
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

uint64 UMurimTimeWeatherSubsystem::PreviewPassTimeDeltaTicks(EMurimPassTimePreset Preset, int32 CustomHours) const
{
	return ClockModel.ComputePassTimeDeltaTicks(Preset, CustomHours);
}

void UMurimTimeWeatherSubsystem::ExecutePassTime(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (bTitleScreenMode)
	{
		return;
	}
	const uint64 DeltaTicks = ClockModel.ComputePassTimeDeltaTicks(Preset, CustomHours);
	WeatherModel.AdvanceForPassTime(ClockModel, DeltaTicks);
	const FMurimWorldEnvironmentSnapshot& DestSnap = WeatherModel.GetSnapshot();
	MotionModel.OnPassTimeSkip(static_cast<int64>(ClockModel.GetTotalTicks()), DestSnap.RainIntensity,
	                           DestSnap.WindGustStrength, ClockModel.GetSeason() != EMurimSeason::Winter);
	StepRegisteredBerths(true);
	RefreshSnapshotsAndOutputs(true);
	DeactivateInactiveWeatherVfx();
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
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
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
		RefreshSnapshotsAndOutputs(false);
		SyncWorldPauseState();
		TimeWeatherChangedDelegate.Broadcast();
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationFocusLost()
{
	if (bTitleScreenMode)
	{
		return;
	}
	// Non-stacking focus-loss guard: do not overwrite bPausedBeforeMenu while a system/modal menu is already open.
	if (!bMenuOpen)
	{
		bPausedBeforeMenu = true;
	}
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

bool UMurimTimeWeatherSubsystem::IsLowTierIndirectBounceActive() const
{
	static IConsoleVariable* const LumenAllow =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	if (LumenAllow)
	{
		return LumenAllow->GetInt() <= 0;
	}
	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		return Settings->GetGraphicsQualityPreset() == EMurimGraphicsQualityPreset::Low;
	}
	return false;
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
	if (ClockModel.IsPaused() || TicksToAdvance == 0)
	{
		return;
	}
	const double StepSec = ClockConfig.BaseTickSeconds;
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
	ClockModel.Configure(OverrideCfg);
	ClockModel.SetPaused(bKeepPaused);
	WeatherModel.SyncAfterClockOverride(ClockModel);
	RefreshSnapshotsAndOutputs();
	SyncWorldPauseState();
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

void UMurimTimeWeatherSubsystem::SetLampTestWeights(TOptional<float> Emission, TOptional<float> Spill)
{
	LampTestEmission = Emission;
	LampTestSpill = Spill;
	PushSnapshotToMpc();
	bHasAppliedUrbanLighting = false;
	UpdateUrbanAndLowTierLighting(CachedMpcSnapshot.UrbanLightWeight, true);
}

bool UMurimTimeWeatherSubsystem::ReadLampTestWeights(float& Emission, float& Spill) const
{
	Spill = LastAppliedUrbanLightWeight;
	return bHasAppliedUrbanLighting && CachedMpcInstance &&
	       CachedMpcInstance->GetScalarParameterValue(MurimMpcParams::UrbanLightWeight, Emission);
}

const ULightComponent* UMurimTimeWeatherSubsystem::FindUrbanLightAt(const FVector& PositionCm) const
{
	for (const FCachedLightEntry& Entry : CachedUrbanLights)
	{
		const ULightComponent* Light = Entry.LightComp.Get();
		if (Light && Light->GetComponentLocation().Equals(PositionCm, 1.0))
		{
			return Light;
		}
	}
	return nullptr;
}

UNiagaraComponent* UMurimTimeWeatherSubsystem::GetBoundVfxComponent(FName SceneTag) const
{
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (SceneTag == GetVfxSceneTag(Idx))
		{
			return CachedVfxComps[Idx].Get();
		}
	}
	return nullptr;
}
#endif

void UMurimTimeWeatherSubsystem::RefreshSnapshotsAndOutputs(bool bForceImmediate)
{
	if (bForceImmediate)
	{
		bHasCheckedCameraShelter = false;
	}
	UpdateCameraShelterAndDistrict();
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	PushMotionSnapshotToMpc();
	UpdateLightingAndVfx(bForceImmediate);
	bOutputsUpToDate = true;
}

void UMurimTimeWeatherSubsystem::RefreshTickOutputs(bool bForceImmediate)
{
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	if (ClockModel.IsPaused())
	{
		PushMotionSnapshotToMpc();
	}
	UpdateLightingAndVfx(bForceImmediate);
	bOutputsUpToDate = true;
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
	CachedMpcSnapshot.PuddleFill = static_cast<float>(S.PuddleFill);

	const EMurimWeatherState ActiveWeather = WeatherModel.GetDisplayWeather();
	// In the two-crossing city snow and runoff follow the simulation. Only immediate weather
	// fixtures saturate the ground at onset. Preserve the original map's precipitation boosts.
	if (!AtmosphereProfile.bActive && ClockModel.GetSeason() == EMurimSeason::Winter &&
	    (ActiveWeather == EMurimWeatherState::Snow || S.SnowIntensity > 0.05))
	{
		const float SnowDrive = FMath::Clamp(static_cast<float>(S.SnowIntensity), 0.0f, 1.0f);
		CachedMpcSnapshot.SnowCover = FMath::Max(CachedMpcSnapshot.SnowCover, FMath::Lerp(0.85f, 1.0f, SnowDrive));
	}
	else if (!AtmosphereProfile.bActive && ClockModel.GetSeason() != EMurimSeason::Winter &&
	         (ActiveWeather == EMurimWeatherState::Rain || S.RainIntensity > 0.05))
	{
		const float RainDrive = FMath::Clamp(static_cast<float>(S.RainIntensity), 0.0f, 1.0f);
		CachedMpcSnapshot.Wetness = FMath::Max(CachedMpcSnapshot.Wetness, FMath::Lerp(0.90f, 1.0f, RainDrive));
		CachedMpcSnapshot.PuddleFill = FMath::Max(CachedMpcSnapshot.PuddleFill, FMath::Lerp(0.75f, 1.0f, RainDrive));
	}
	CachedMpcSnapshot.MorningMistWeight = static_cast<float>(S.MorningMistWeight);
	CachedMpcSnapshot.SunbeamIntensity = static_cast<float>(S.SunbeamIntensity);
	CachedMpcSnapshot.WarmFloraActivity = static_cast<float>(S.WarmFloraActivity);
	CachedMpcSnapshot.WarmFloraYellowing = static_cast<float>(S.WarmFloraYellowing);
	CachedMpcSnapshot.BlossomPetalWeight = static_cast<float>(S.BlossomPetalWeight);
	CachedMpcSnapshot.SunlitMoteWeight = static_cast<float>(S.SunlitMoteWeight);
	CachedMpcSnapshot.FireflyWeight = static_cast<float>(S.FireflyWeight);
	CachedMpcSnapshot.WindGustStrength = IsShuangjinCityWorld()
	                                         ? static_cast<float>(MotionModel.GetSnapshot().Gust012[2])
	                                         : static_cast<float>(S.WindGustStrength);
	CachedMpcSnapshot.UrbanLightWeight = static_cast<float>(S.UrbanLightWeight);

	CachedMpcSnapshot.WindDirection =
	    FLinearColor(static_cast<float>(S.WindDirection.X), static_cast<float>(S.WindDirection.Y), 0.0f, 0.0f);
	CachedMpcSnapshot.SunDirection = ToLinearColor(S.SunDirection);
	CachedMpcSnapshot.MoonDirection = ToLinearColor(S.MoonDirection);
	CachedMpcSnapshot.SeasonalFoliageTint = FLinearColor(S.SeasonalFoliageTint.R, S.SeasonalFoliageTint.G,
	                                                     S.SeasonalFoliageTint.B, S.SeasonalFoliageTint.A);
	CachedMpcSnapshot.ShelterBoundsMinMax = FLinearColor(ShelterBoundsMinMaxCm.X, ShelterBoundsMinMaxCm.Y,
	                                                     ShelterBoundsMinMaxCm.Z, ShelterBoundsMinMaxCm.W);
}

void UMurimTimeWeatherSubsystem::PushSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedMpcInstance;
	if (!Mpc)
	{
		return;
	}

	const bool bForce = !bHasPushedMpcSnapshot;
	float PaperWeight = CachedMpcSnapshot.UrbanLightWeight;
#if !UE_BUILD_SHIPPING
	PaperWeight = LampTestEmission.Get(PaperWeight);
#endif
	for (const FMpcScalarField& Entry : MpcScalarFields)
	{
		SetMpcScalarIfChanged(Mpc, *Entry.ParamName, CachedMpcSnapshot.*Entry.Field, LastPushedMpcSnapshot.*Entry.Field,
		                      bForce);
	}
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::UrbanLightWeight, PaperWeight, LastPushedMpcSnapshot.UrbanLightWeight,
	                      bForce);
	for (const FMpcVectorField& Entry : MpcVectorFields)
	{
		SetMpcVectorIfChanged(Mpc, *Entry.ParamName, CachedMpcSnapshot.*Entry.Field, LastPushedMpcSnapshot.*Entry.Field,
		                      bForce);
	}
	bHasPushedMpcSnapshot = true;
}

void UMurimTimeWeatherSubsystem::RegisterShelterVolume(AMurimInteriorShelterVolume* Volume)
{
	if (!Volume)
	{
		return;
	}
	const FBox Bounds = ComputeShelterWorldBounds(*Volume);
	const FObjectKey Key(Volume);
	if (CachedShelterVolumeKeys.Contains(Key))
	{
		for (FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
		{
			if (Entry.Volume.Get() == Volume)
			{
				Entry.WorldBounds = Bounds;
				bRoomLampIndexDirty = true;
				return;
			}
		}
	}
	CachedShelterVolumeKeys.Add(Key);
	CachedShelterVolumes.Add(FCachedShelterVolumeEntry{Volume, Bounds, 0.0, {}});
	bRoomLampIndexDirty = true;
	bHasCheckedCameraShelter = false;
}

void UMurimTimeWeatherSubsystem::UnregisterShelterVolume(AMurimInteriorShelterVolume* Volume)
{
	if (Volume)
	{
		CachedShelterVolumeKeys.Remove(FObjectKey(Volume));
	}
	CachedShelterVolumes.RemoveAll([Volume](const FCachedShelterVolumeEntry& Entry)
	                               { return !Entry.Volume.IsValid() || Entry.Volume.Get() == Volume; });
	bRoomLampIndexDirty = true;
	bHasCheckedCameraShelter = false;
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::ResetShelterDataForDeferredTest()
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild.Reset();
	}
	bShelterDataReady = false;
	ShelterGrid = FMurimShelterGrid();
	ShelterRoofBoxArray.Reset();
	OpenAirBuildingIds.Reset();
	ShelterBoundsMinMaxCm = FVector4f(0.0f, 0.0f, 0.0f, 0.0f);
}

void UMurimTimeWeatherSubsystem::BeginAsyncShelterGridPreloadForTest()
{
	DispatchAsyncShelterGridPreload();
}
#endif

void UMurimTimeWeatherSubsystem::RegisterBerthActor(AMurimBerthActor* Berth)
{
	if (!Berth)
	{
		return;
	}
	const FObjectKey Key(Berth);
	if (!CachedBerthKeys.Contains(Key))
	{
		CachedBerthKeys.Add(Key);
		CachedBerths.Add(Berth);
	}
}

void UMurimTimeWeatherSubsystem::UnregisterBerthActor(AMurimBerthActor* Berth)
{
	if (Berth)
	{
		CachedBerthKeys.Remove(FObjectKey(Berth));
		CachedBerths.RemoveAll([Berth](const TWeakObjectPtr<AMurimBerthActor>& Ptr)
		                       { return !Ptr.IsValid() || Ptr.Get() == Berth; });
	}
}

void UMurimTimeWeatherSubsystem::RefreshShuangjinCityWorldFlag()
{
	bCachedIsShuangjinCityWorld = false;
	if (const UWorld* World = GetWorld())
	{
		bCachedIsShuangjinCityWorld = World->GetMapName().Contains(TEXT("L_Shuangjin"), ESearchCase::IgnoreCase);
	}
}

bool UMurimTimeWeatherSubsystem::IsShuangjinCityWorld() const
{
#if !UE_BUILD_SHIPPING
	if (ForcedShuangjinCityMode.IsSet())
	{
		return ForcedShuangjinCityMode.GetValue();
	}
#endif
	return bCachedIsShuangjinCityWorld;
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::SetForceShuangjinCityModeForTest(TOptional<bool> bForceCityMode)
{
	ForcedShuangjinCityMode = bForceCityMode;
	RefreshSnapshotsAndOutputs();
}

bool UMurimTimeWeatherSubsystem::RebuildShelterGridFromShelters(const TArray<FMurimBuildingShelterSpec>& InShelters)
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	BuildingShelters = InShelters;
	BuildShelterRoofBoxesArray();
	bShelterDataReady = true;
	bHasCheckedCameraShelter = false;
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (UNiagaraComponent* Comp = CachedVfxComps[Idx].Get())
		{
			PushShelterRoofBoxesToVfx(Comp);
			bVfxShelterPushed[Idx] = true;
		}
	}
	return ShelterGrid.IsValidCompleteGrid();
}
#endif

void UMurimTimeWeatherSubsystem::PushMotionSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedSJMotionMpcInstance;
	if (!Mpc)
	{
		return;
	}
	const FMurimMotionSnapshot& MS = MotionModel.GetSnapshot();
	const float PhaseSecF = static_cast<float>(MS.PhaseSec);
	const float RunoffF = static_cast<float>(MS.Runoff01);
	const FLinearColor GustCol(static_cast<float>(MS.Gust012[0]), static_cast<float>(MS.Gust012[1]),
	                           static_cast<float>(MS.Gust012[2]),
	                           AtmosphereProfile.bActive && IsLowTierIndirectBounceActive() ? 1.0f : 0.0f);

	SetMpcScalarIfChanged(Mpc, MurimSJMotionMpcParams::PhaseSec, PhaseSecF, LastPushedMotionPhaseSec,
	                      !bHasPushedMotionConfigToMpc);
	SetMpcScalarIfChanged(Mpc, MurimSJMotionMpcParams::Runoff01, RunoffF, LastPushedMotionRunoff01,
	                      !bHasPushedMotionConfigToMpc);
	SetMpcVectorIfChanged(Mpc, MurimSJMotionMpcParams::Gust012, GustCol, LastPushedMotionGust012,
	                      !bHasPushedMotionConfigToMpc);

	if (bHasPushedMotionConfigToMpc)
	{
		return;
	}
	const FMurimMotionConfig& MC = MotionModel.GetConfig();
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::WaveParams,
	    FLinearColor(static_cast<float>(MC.WavePeriodsSec[0]), static_cast<float>(MC.WavePeriodsSec[1]),
		             static_cast<float>(MC.WaveWeights[0]), static_cast<float>(MC.WaveWeights[1])));
	Mpc->SetVectorParameterValue(MurimSJMotionMpcParams::Speed0, FLinearColor(static_cast<float>(MC.SpeedCmSec[0]),
	                                                                          static_cast<float>(MC.SpeedCmSec[1]),
	                                                                          static_cast<float>(MC.SpeedCmSec[2]),
	                                                                          static_cast<float>(MC.SpeedCmSec[3])));
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::Speed1,
	    FLinearColor(static_cast<float>(MC.SpeedCmSec[4]), static_cast<float>(MC.SpeedCmSec[5]), 0.0f, 0.0f));
	Mpc->SetVectorParameterValue(MurimSJMotionMpcParams::Amp0, FLinearColor(static_cast<float>(MC.AmplitudeCm[0]),
	                                                                        static_cast<float>(MC.AmplitudeCm[1]),
	                                                                        static_cast<float>(MC.AmplitudeCm[2]),
	                                                                        static_cast<float>(MC.AmplitudeCm[3])));
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::Amp1,
	    FLinearColor(static_cast<float>(MC.AmplitudeCm[4]), static_cast<float>(MC.AmplitudeCm[5]), 0.0f, 0.0f));
	bHasPushedMotionConfigToMpc = true;
}

void UMurimTimeWeatherSubsystem::StepRegisteredBerths(bool bForceAll)
{
	if (CachedBerths.IsEmpty())
	{
		return;
	}
	const double PhaseSec = MotionModel.GetSnapshot().PhaseSec;
	FMurimViewPose View;
	const bool bHasView = ResolveViewPose(View);
	constexpr double TeleportDistSqCm = 2500.0 * 2500.0;
	const bool bTeleportSnap =
	    bHasView && (!bHasLastBerthCamLoc || FVector::DistSquared(View.LensCm, LastBerthCamLocCm) > TeleportDistSqCm);
	if (bHasView)
	{
		LastBerthCamLocCm = View.LensCm;
		bHasLastBerthCamLoc = true;
	}
	const FBerthStepQuery Query{View.LensCm, BerthStepCounter++, bHasView, bForceAll,
	                            bHasView && !bForceAll && !bTeleportSnap};

	bool bHasStale = false;
	for (int32 Idx = 0; Idx < CachedBerths.Num(); ++Idx)
	{
		AMurimBerthActor* Berth = CachedBerths[Idx].Get();
		if (!Berth)
		{
			bHasStale = true;
			continue;
		}
		double DistCm = 0.0;
		if (ResolveBerthStepDistance(*Berth, static_cast<uint32>(Idx), Query, DistCm))
		{
			Berth->ApplyMotionPose(MotionModel, PhaseSec, DistCm);
		}
	}
	if (bHasStale)
	{
		CachedBerths.RemoveAll([](const TWeakObjectPtr<AMurimBerthActor>& Ptr) { return !Ptr.IsValid(); });
	}
}

float UMurimTimeWeatherSubsystem::EvaluateCachedShelterSuppression(const FVector& WorldPointCm)
{
	if (bTitleScreenMode && !GIsAutomationTesting)
	{
		bCameraInsideBuilding = false;
		RoomLampLuxTarget = FLinearColor::Black;
		return 0.0f;
	}
	EnsureShelterDataReady();
	float MaxSuppression = 0.0f;
	if (ShelterGrid.IsPointSheltered(WorldPointCm.X, WorldPointCm.Y, WorldPointCm.Z))
	{
		MaxSuppression = 1.0f;
	}
	bool bHasStale = false;
	bCameraInsideBuilding = false;
	RoomLampLuxTarget = FLinearColor::Black;
	for (FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
	{
		const AMurimInteriorShelterVolume* Volume = Entry.Volume.Get();
		if (!Volume)
		{
			bHasStale = true;
			continue;
		}
		if (!Entry.WorldBounds.IsInsideOrOn(WorldPointCm) || !Volume->ContainsWorldPoint(WorldPointCm))
		{
			continue;
		}
		MaxSuppression = FMath::Max(MaxSuppression, Volume->GetFogSuppressionAlpha());
		// An open shed keeps the rain off. The eye still sees the street and the sky lights the floor.
		if (OpenAirBuildingIds.Contains(Volume->GetBuildingId()))
		{
			continue;
		}
		bCameraInsideBuilding = true;
		if (AtmosphereProfile.bActive)
		{
			RoomLampLuxTarget = ComputeRoomLampLux(Entry, WorldPointCm);
		}
	}
	if (bHasStale)
	{
		CachedShelterVolumes.RemoveAll([](const FCachedShelterVolumeEntry& Entry)
		                               { return !Entry.Volume.IsValid(); });
		CachedShelterVolumeKeys.Reset();
		for (const FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
		{
			if (const AMurimInteriorShelterVolume* Volume = Entry.Volume.Get())
			{
				CachedShelterVolumeKeys.Add(FObjectKey(Volume));
			}
		}
		bRoomLampIndexDirty = true;
	}
	return MaxSuppression;
}

void UMurimTimeWeatherSubsystem::UpdateCameraShelterAndDistrict()
{
	FMurimViewPose View;
	if (!ResolveViewPose(View))
	{
		return;
	}

	ActiveDistrict = DistrictModel.ResolveDistrict(View.BodyCm.X, View.BodyCm.Y);
	const FVector& CamWorldLoc = View.LensCm;
	if (bHasCheckedCameraShelter && CamWorldLoc.Equals(LastCheckedCameraPosCm, 1.0))
	{
		return;
	}
	bHasCheckedCameraShelter = true;
	LastCheckedCameraPosCm = CamWorldLoc;

	const float PrevShelterAlpha = LastCameraShelterAlpha;
	LastCameraShelterAlpha = EvaluateCachedShelterSuppression(CamWorldLoc);
	// The city's pockets sit on open water, so a camera under a roof must not thin the far canal.
	if (!AtmosphereProfile.bActive && !FMath::IsNearlyEqual(PrevShelterAlpha, LastCameraShelterAlpha, 0.05f))
	{
		const float ShelterFogScale = FMath::Lerp(1.0f, 0.25f, LastCameraShelterAlpha);
		DriveLocalFogVolumes(ShelterFogScale, true);
	}
}

void UMurimTimeWeatherSubsystem::UpdateFrustumTrackedVfxLocations()
{
	FMurimViewPose Pose;
	if (!ResolveViewPose(Pose))
	{
		return;
	}
	const FVector& CamLoc = Pose.LensCm;
	if (bHasVfxTrackPose && CamLoc.Equals(LastVfxTrackCamLoc, 25.0) &&
	    FMath::IsNearlyEqual(Pose.YawDeg, LastVfxTrackYawDeg, 2.0))
	{
		return;
	}
	bHasVfxTrackPose = true;
	LastVfxTrackCamLoc = CamLoc;
	LastVfxTrackYawDeg = Pose.YawDeg;
	const FVector ForwardXY =
	    FRotator(0.0, Pose.YawDeg, 0.0).Vector().GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector AheadXY(CamLoc.X + ForwardXY.X * 1400.0, CamLoc.Y + ForwardXY.Y * 1400.0, CamLoc.Z);

	auto TrackSlotIfActive = [this, &AheadXY, &CamLoc](EVfxSlot Slot, double ZOffsetCm)
	{
		const int32 SlotIdx = static_cast<int32>(Slot);
		if (GetVfxSpawnRateForSlot(SlotIdx, CachedMpcSnapshot) > 0.001f)
		{
			UpdateVfxLocation(CachedVfxComps[SlotIdx].Get(), FVector(AheadXY.X, AheadXY.Y, CamLoc.Z + ZOffsetCm));
		}
	};
	TrackSlotIfActive(EVfxSlot::Rain, 1800.0);
	TrackSlotIfActive(EVfxSlot::Snow, 1200.0);
	TrackSlotIfActive(EVfxSlot::AutumnLeaves, 900.0);
	TrackSlotIfActive(EVfxSlot::WindGust, 200.0);
}

void UMurimTimeWeatherSubsystem::UpdateLightingAndVfx(bool bForceImmediate)
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	const FWeatherBlendWeights WB = ComputeWeatherBlendWeights(CachedMpcSnapshot);
	const bool bLowTierBounce = IsLowTierIndirectBounceActive();

	if (!DriveAtmosphereProfile(bForceImmediate))
	{
		DriveCelestialLights(FCelestialLights{CachedSunLight.Get(), CachedMoonLight.Get(), bForceImmediate}, S, W,
		                     CachedMpcSnapshot);
		DriveSkyLight(CachedSkyLight.Get(), W, WB, bLowTierBounce);
		DrivePostProcessVolume(CachedPostProcessVolume.Get(), W, WB);
		DriveHeightFog(CachedHeightFog.Get(), W, CachedMpcSnapshot);

		const float ShelterFogScale = FMath::Lerp(1.0f, 0.25f, LastCameraShelterAlpha);
		DriveLocalFogVolumes(ShelterFogScale, bForceImmediate);
	}
	UpdateUrbanAndLowTierLighting(CachedMpcSnapshot.UrbanLightWeight, bForceImmediate);
	UpdateFairWeatherProps();

	UpdateCanopyShaftsTransform(CachedCanopyShaftsActor.Get(), S.SunDirection,
	                            CachedMpcSnapshot.SunbeamIntensity > 0.05f && W.Day > 0.15f, bForceImmediate);
	UpdateFrustumTrackedVfxLocations();

	const float SimSpeed = S.bSimulationPaused ? 0.0f : 1.0f;
	const FVector WindVec(S.WindDirection.X * S.WindGustStrength, S.WindDirection.Y * S.WindGustStrength, 0.0);

	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UpdateNiagaraSystem(static_cast<EVfxSlot>(Idx), GetVfxSpawnRateForSlot(Idx, CachedMpcSnapshot), SimSpeed,
		                    WindVec);
	}
	UpdateFlameVfxSystems(SimSpeed, WindVec);
	UpdateLocalVfxSystems(SimSpeed, WindVec);
	UpdateVfxDistanceCulling(bForceImmediate);
}

void UMurimTimeWeatherSubsystem::RebuildRoomLampIndex()
{
	constexpr double StoreyCm = 400.0;
	for (FCachedShelterVolumeEntry& RoomEntry : CachedShelterVolumes)
	{
		RoomEntry.RoomLamps.Reset();
		RoomEntry.RoomAreaSqM = 0.0;
		const AMurimInteriorShelterVolume* Room = RoomEntry.Volume.Get();
		const UBoxComponent* Box = Room ? Room->GetShelterBoxComponent() : nullptr;
		if (Box)
		{
			const FVector Half = Box->GetScaledBoxExtent();
			RoomEntry.RoomAreaSqM = (8.0 * Half.X * Half.Y + 4.0 * (Half.X + Half.Y) * StoreyCm) * 1e-4;
		}
	}
	for (const FCachedLightEntry& LightEntry : CachedUrbanLights)
	{
		const UPointLightComponent* const Lamp = Cast<UPointLightComponent>(LightEntry.LightComp.Get());
		if (!Lamp)
		{
			continue;
		}
		const FVector At = Lamp->GetComponentLocation();
		FLinearColor Colour(Lamp->LightColor);
		if (Lamp->bUseTemperature)
		{
			Colour *= FLinearColor::MakeFromColorTemperature(Lamp->Temperature);
		}
		const FRoomLampEntry LampInfo{At, FMath::Max(1.0, static_cast<double>(Lamp->AttenuationRadius)),
		                              Colour * LightEntry.BaseIntensity};
		for (FCachedShelterVolumeEntry& RoomEntry : CachedShelterVolumes)
		{
			const AMurimInteriorShelterVolume* Room = RoomEntry.Volume.Get();
			if (Room && RoomEntry.WorldBounds.IsInsideOrOn(At) && Room->ContainsWorldPoint(At))
			{
				RoomEntry.RoomLamps.Add(LampInfo);
			}
		}
	}
	bRoomLampIndexDirty = false;
}

/** Low has no Lumen, so a wall that no lamp sees is black. This is the light such a wall would get back: what the lamps
    of this storey give out, spread evenly over its floor, ceiling and walls. A dark house returns nothing. */
FLinearColor UMurimTimeWeatherSubsystem::ComputeRoomLampLux(const FCachedShelterVolumeEntry& Room,
                                                            const FVector& EyeCm)
{
	if (!IsLowTierIndirectBounceActive())
	{
		return FLinearColor::Black;
	}
	if (bRoomLampIndexDirty)
	{
		RebuildRoomLampIndex();
	}
	if (Room.RoomAreaSqM <= 1.0 || Room.RoomLamps.IsEmpty())
	{
		return FLinearColor::Black;
	}
	constexpr double SameStoreyCm = 250.0;
	FLinearColor Lumens = FLinearColor::Black;
	for (const FRoomLampEntry& Lamp : Room.RoomLamps)
	{
		if (FMath::Abs(Lamp.LocationCm.Z - EyeCm.Z) > SameStoreyCm)
		{
			continue;
		}
		// A lamp counts in full inside its reach and no more at twice that, so a dark back room stays dark.
		const float Near =
		    static_cast<float>(FMath::Clamp(2.0 - FVector::Dist(Lamp.LocationCm, EyeCm) / Lamp.AttenuationRadiusCm,
		                                    0.0, 1.0));
		Lumens += Lamp.ColoredLumens * Near;
	}
	return Lumens * static_cast<float>(1.0 / Room.RoomAreaSqM);
}

void UMurimTimeWeatherSubsystem::StepIndoorExposure(float DeltaTime)
{
	constexpr float AdaptSeconds = 1.5f;
	constexpr float LuxSnapEps = 1e-2f;
	const float Target = bCameraInsideBuilding ? 1.0f : 0.0f;
	if (!AtmosphereProfile.bActive ||
	    (IndoorExposure01 == Target && RoomLampLux.Equals(RoomLampLuxTarget, LuxSnapEps)))
	{
		return;
	}
	IndoorExposure01 = FMath::FInterpConstantTo(IndoorExposure01, Target, DeltaTime, 1.0f / AdaptSeconds);
	RoomLampLux = FMath::CInterpTo(RoomLampLux, RoomLampLuxTarget, DeltaTime, 4.0f / AdaptSeconds);
	if (RoomLampLux.Equals(RoomLampLuxTarget, LuxSnapEps))
	{
		RoomLampLux = RoomLampLuxTarget;
	}
	ApplyIndoorLight();
}

void UMurimTimeWeatherSubsystem::UpdateFairWeatherProps()
{
	constexpr float TakeInAt = 0.10f;
	constexpr float PutOutAt = 0.02f;
	const float Fall = FMath::Max(CachedMpcSnapshot.RainIntensity, CachedMpcSnapshot.SnowIntensity);
	const bool bOut = bFairWeatherPropsOut ? Fall < TakeInAt : Fall < PutOutAt;
	if (bOut == bFairWeatherPropsOut)
	{
		return;
	}
	bFairWeatherPropsOut = bOut;
	for (const TWeakObjectPtr<AActor>& Prop : CachedFairWeatherProps)
	{
		if (AActor* const Actor = Prop.Get())
		{
			Actor->SetActorHiddenInGame(!bOut);
			Actor->SetActorEnableCollision(bOut);
		}
	}
}

void UMurimTimeWeatherSubsystem::UseCityTranslucencyGrid(bool bLumen)
{
	// UE 5.8 indexes visibility with a power-of-two shift. At 48 px the grid and the 32 px
	// visibility steps disagree, cutting a rectangle out of the fog beside a roof.
	static IConsoleVariable* const Grid =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.TranslucencyVolume.GridPixelSize"));
	static IConsoleVariable* const Volume =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.TranslucencyVolume.Enable"));
	if (!Grid || !Volume)
	{
		return;
	}

	// Console variables outlive the world. Keep one tagged value through overlapping world lifetimes.
	static const FName CityTag(TEXT("Murim.Crossings.TranslucencyGrid"));
	static int32 CityWorlds = 0;
	const bool bEpic = bLumen && Volume->GetInt() != 0 &&
	                   Scalability::GetQualityLevels().GlobalIlluminationQuality == 3;
	if (bCityTranslucencyGrid != bEpic)
	{
		bCityTranslucencyGrid = bEpic;
		CityWorlds += bEpic ? 1 : -1;
		if (CityWorlds == 0)
		{
			Grid->Unset(ECVF_SetByScalability, CityTag);
		}
	}

	// A preset reapplication can replace our tag even without changing the tier. Honour higher priorities.
	if (bEpic && Grid->GetInt() == 48 && (Grid->GetFlags() & ECVF_SetByMask) == ECVF_SetByScalability)
	{
		Grid->Set(32, ECVF_SetByScalability, CityTag);
		UE_LOG(LogMurimGame, Log, TEXT("Crossings translucency grid %d px"), Grid->GetInt());
	}
}

void UMurimTimeWeatherSubsystem::UseCitySkyOcclusion(bool bWanted)
{
	// Without Lumen every furnished room reads as open sky. Only the city with its own air asks for this on Low, so
	// the shared quality levels, Home Valley and the older city map keep their look.
	struct FSkyOcclusionSetting
	{
		const TCHAR* Name;
		float Value;
	};
	static constexpr FSkyOcclusionSetting Settings[] = {
	    {TEXT("r.DistanceFieldAO"), 1.0f},
	    {TEXT("r.AOQuality"), 1.0f},
	    {TEXT("r.AmbientOcclusionLevels"), 1.0f},
	    // The default cone test draws black blotches and ghosted reflections on interior timber.
	    {TEXT("r.AOSpecularOcclusionMode"), 0.0f},
	    // At the Low bias the shadows of thin staves and lattices under a lamp break into beads.
	    {TEXT("r.Shadow.Virtual.ResolutionLodBiasLocal"), 0.0f},
	    // Low drops lamps so early that upper floors and the signal tower go dark across the court.
	    {TEXT("r.LightMaxDrawDistanceScale"), 0.7f},
	    // 1,024 pages overflow as soon as a room gets sharper sun shadows.
	    {TEXT("r.Shadow.Virtual.MaxPhysicalPages"), 2048.0f}};
	static IConsoleVariable* CachedVars[UE_ARRAY_COUNT(Settings)] = {};
	static bool bVarsResolved = false;
	ResolveCityCVarsOnce(Settings, CachedVars, bVarsResolved);

	static const FName CitySkyTag(TEXT("Murim.Crossings.SkyOcclusion"));
	static int32 CitySkyOcclusionWorlds = 0;
	if (bCitySkyOcclusion != bWanted)
	{
		bCitySkyOcclusion = bWanted;
		CitySkyOcclusionWorlds += bWanted ? 1 : -1;
		LetSkyThroughLeaves(bWanted);
		if (!bWanted && CitySkyOcclusionWorlds == 0)
		{
			for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Settings); ++Idx)
			{
				UnsetCityScalabilityCVar(CachedVars[Idx], CitySkyTag);
			}
		}
	}
	if (!bWanted)
	{
		return;
	}
	// A preset reapplication writes untagged ECVF_SetByScalability values on top; re-apply our tagged city overrides.
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Settings); ++Idx)
	{
		SetCityScalabilityCVar(CachedVars[Idx], Settings[Idx].Value, CitySkyTag);
	}
}

void UMurimTimeWeatherSubsystem::LetSkyThroughLeaves(bool bWanted)
{
	// Low asks distance fields what hides the sky. A crown's field is one soft lump: it smeared the moonlit street below
	// and darkened its own leaves. Its real shadow still falls. Lumen on the other presets keeps the crowns.
	for (const TWeakObjectPtr<UPrimitiveComponent>& Crown : OpenCrowns)
	{
		if (UPrimitiveComponent* const Component = Crown.Get())
		{
			Component->SetAffectDistanceFieldLighting(true);
		}
	}
	OpenCrowns.Reset();
	if (!bWanted)
	{
		return;
	}
	for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& WeakBatch : CachedFoliageCrownComps)
	{
		if (UInstancedStaticMeshComponent* const Batch = WeakBatch.Get(); Batch && Batch->bAffectDistanceFieldLighting)
		{
			Batch->SetAffectDistanceFieldLighting(false);
			OpenCrowns.Add(Batch);
		}
	}
}

void UMurimTimeWeatherSubsystem::UseCityShadows(bool bCity)
{
	// A low sun through a lattice drew stairs on the floor instead of bars. Sharper sun shadows cost VSM pages on Epic,
	// so only a room gets them, only by day, with doorway hysteresis and a capped -1.0 bias on Epic.
	struct FShadowSetting
	{
		const TCHAR* Name;
		float Low;
		float Epic;
	};
	static constexpr FShadowSetting Settings[] = {
	    {TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"), -0.5f, -1.0f},
	    {TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectionalMoving"), -0.5f, -1.0f}};
	static IConsoleVariable* CachedVars[UE_ARRAY_COUNT(Settings)] = {};
	static bool bVarsResolved = false;
	ResolveCityCVarsOnce(Settings, CachedVars, bVarsResolved);

	static const FName CityShadowTag(TEXT("Murim.Crossings.Shadows"));
	static int32 CityShadowWorlds = 0;
	const bool bRoomActive = (CityShadowTier != 0) ? (IndoorExposure01 >= 0.45f) : (IndoorExposure01 > 0.55f);
	const bool bSunnyRoom = bCity && bRoomActive && CachedMpcSnapshot.SunDirection.B > -0.15f;
	const int32 Tier = !bSunnyRoom                                            ? 0
	                   : IsLowTierIndirectBounceActive()                      ? 1
	                   : Scalability::GetQualityLevels().ShadowQuality >= 3 ? 2
	                                                                          : 0;
	const bool bWantOverride = Tier != 0;
	if (bCityShadowOverride != bWantOverride)
	{
		bCityShadowOverride = bWantOverride;
		CityShadowWorlds += bWantOverride ? 1 : -1;
		if (!bWantOverride && CityShadowWorlds == 0)
		{
			for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Settings); ++Idx)
			{
				UnsetCityScalabilityCVar(CachedVars[Idx], CityShadowTag);
			}
		}
	}
	CityShadowTier = Tier;
	if (!bWantOverride)
	{
		return;
	}
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Settings); ++Idx)
	{
		SetCityScalabilityCVar(CachedVars[Idx], Tier == 1 ? Settings[Idx].Low : Settings[Idx].Epic, CityShadowTag);
	}
}

bool UMurimTimeWeatherSubsystem::InvalidateOneLampShadow(FCachedLightEntry& Entry)
{
	ULightComponent* const LightComp = Entry.LightComp.Get();
	if (!LightComp || !LightComp->IsVisible() || !LightComp->CastShadows ||
	    LightComp->Mobility != EComponentMobility::Movable)
	{
		return false;
	}
	constexpr double MaxRefreshDistSqCm = 8500.0 * 8500.0;
	if (FVector::DistSquared(LightComp->GetComponentLocation(), LastCheckedCameraPosCm) > MaxRefreshDistSqCm)
	{
		return false;
	}
	// A 0.01 deg alternating yaw on an omnidirectional point light shifts WorldToLight in UE's FLocalLightCacheKey
	// without recreating the scene proxy or nudging light position, invalidating only this lamp's VSM cache.
	Entry.bRefreshYawToggle = !Entry.bRefreshYawToggle;
	LightComp->AddRelativeRotation(FRotator(0.0, Entry.bRefreshYawToggle ? 0.01 : -0.01, 0.0));
	++LampShadowRefreshCount;
	return true;
}

void UMurimTimeWeatherSubsystem::RefreshLampShadowBatch(int32 MaxLamps)
{
	const int32 Total = ShadowUrbanLightIndices.Num();
	if (Total <= 0)
	{
		LampShadowRefreshes = 0;
		LampShadowWaveProgress = 0;
		return;
	}
	int32 Refreshed = 0;
	while (LampShadowWaveProgress < Total && Refreshed < MaxLamps)
	{
		const int32 LightIdx = ShadowUrbanLightIndices[LampShadowCursor % Total];
		LampShadowCursor = (LampShadowCursor + 1) % Total;
		++LampShadowWaveProgress;
		if (CachedUrbanLights.IsValidIndex(LightIdx) && InvalidateOneLampShadow(CachedUrbanLights[LightIdx]))
		{
			++Refreshed;
		}
	}
	if (LampShadowWaveProgress >= Total)
	{
		LampShadowWaveProgress = 0;
		LampShadowRefreshes = FMath::Max(0, LampShadowRefreshes - 1);
	}
}

void UMurimTimeWeatherSubsystem::StepLampShadowRefresh(float DeltaTime)
{
	// Lamps keep cached VSM pages once drawn. As the camera travels into finer Nanite LODs at night, refresh active
	// nearby shadow-casting lamps progressively (2 lamps per step) instead of globally flushing every local light.
	if (!AtmosphereProfile.bActive || LastAppliedUrbanLightWeight <= 0.005f || ShadowUrbanLightIndices.IsEmpty())
	{
		LampShadowRefreshes = 0;
		LampShadowWaveProgress = 0;
		LampShadowAge = 0.0f;
		return;
	}
	constexpr double StepCm = 450.0;
	constexpr float WaveGapSec = 1.8f;
	constexpr float BatchIntervalSec = 0.15f;
	constexpr int32 AfterStoppingWaves = 2;
	constexpr int32 MaxLampsPerStep = 1;
	if (!LastCheckedCameraPosCm.Equals(LampShadowEyeCm, StepCm))
	{
		LampShadowEyeCm = LastCheckedCameraPosCm;
		LampShadowRefreshes = AfterStoppingWaves;
	}
	if (LampShadowRefreshes <= 0)
	{
		return;
	}
	LampShadowAge += DeltaTime;
	const float WaitSec = (LampShadowWaveProgress == 0) ? WaveGapSec : BatchIntervalSec;
	if (LampShadowAge < WaitSec)
	{
		return;
	}
	LampShadowAge = 0.0f;
	RefreshLampShadowBatch(MaxLampsPerStep);
}

void UMurimTimeWeatherSubsystem::ApplyIndoorLight()
{
	// Low has no Lumen, so nothing stops the sky light at a wall. Indoors it is dimmed instead of raising the exposure.
	const float Eased = FMath::SmoothStep(0.0f, 1.0f, IndoorExposure01);
	const bool bLowTier = IsLowTierIndirectBounceActive();
	UseCityTranslucencyGrid(!bLowTier);
	UseCitySkyOcclusion(bLowTier);
	UseCityShadows(true);
	if (APostProcessVolume* const Grade = CachedPostProcessVolume.Get())
	{
		// Keep contact under cargo and feet at a consistent scale as the eye approaches.
		// On Low the default view-space radius spreads occlusion across whole slabs.
		Grade->Settings.bOverride_AmbientOcclusionRadius = bLowTier;
		Grade->Settings.bOverride_AmbientOcclusionRadiusInWS = bLowTier;
		Grade->Settings.AmbientOcclusionRadius = 60.0f;
		Grade->Settings.AmbientOcclusionRadiusInWS = true;
		Grade->Settings.AutoExposureBias = ProfileExposureBias + (bLowTier ? ProfileLowIndoorBias : ProfileIndoorBias) * Eased;
		Grade->Settings.AutoExposureMinBrightness = FMath::Lerp(ProfileEvMin, FMath::Min(ProfileEvMin, ProfileIndoorEvMin), Eased);
	}
	ASkyLight* const SkyActor = CachedSkyLight.Get();
	if (USkyLightComponent* const Sky = SkyActor ? SkyActor->GetLightComponent() : nullptr)
	{
		const bool bSettled = (IndoorExposure01 <= 0.0f || IndoorExposure01 >= 1.0f);
		const float IntensityTol = bSettled ? 0.002f : 0.01f;
		const float Target = ProfileSkyIntensity * (bLowTier ? FMath::Lerp(1.0f, ProfileLowIndoorSky, Eased) : 1.0f);
		if (!FMath::IsNearlyEqual(Sky->Intensity, Target, IntensityTol))
		{
			Sky->SetIntensity(Target);
		}
		const FLinearColor Tint =
		    bLowTier ? FMath::Lerp(FLinearColor::White, ProfileLowIndoorTint, Eased) : FLinearColor::White;
		const FLinearColor Color = ProfileSkyColor * Tint;
		if (ShouldUpdateSkyColor(Sky->LightColor, Color.ToFColor(true), bSettled))
		{
			Sky->SetLightColor(Color);
		}
		// The occlusion tint reaches a surface only as far as the sky does not, and is added as radiance.
		const float LampWeight = FMath::Max(LastAppliedUrbanLightWeight, 0.0f);
		const FLinearColor Bounce =
		    bLowTier ? RoomLampLux * ProfileLowLampBounce * (LampWeight * UE_INV_PI) : FLinearColor::Black;
		const FColor TargetTint = FLinearColor(Bounce.R, Bounce.G, Bounce.B, 1.0f).ToFColor(true);
		if (ShouldUpdateSkyColor(Sky->OcclusionTint, TargetTint, bSettled))
		{
			Sky->SetOcclusionTint(TargetTint);
		}
	}
}

void UMurimTimeWeatherSubsystem::ApplyAtmosphereLocalFog(float PocketRadial, float PocketHeight,
                                                         const FLinearColor& Albedo, bool bForceImmediate)
{
	const float ExtEps = bForceImmediate ? 1e-4f : 1e-3f;
	const float AlbedoEps = bForceImmediate ? 1e-4f : 2e-3f;
	if (CachedLocalFogState.bValid &&
	    FMath::IsNearlyEqual(CachedLocalFogState.RadialExtinction, PocketRadial, ExtEps) &&
	    FMath::IsNearlyEqual(CachedLocalFogState.HeightExtinction, PocketHeight, ExtEps) &&
	    CachedLocalFogState.Albedo.Equals(Albedo, AlbedoEps))
	{
		return;
	}
	for (const TWeakObjectPtr<ULocalFogVolumeComponent>& WeakComp : CachedLocalFogVolumes)
	{
		if (ULocalFogVolumeComponent* Comp = WeakComp.Get())
		{
			Comp->SetRadialFogExtinction(PocketRadial);
			Comp->SetHeightFogExtinction(PocketHeight);
			Comp->SetFogAlbedo(Albedo);
		}
	}
	CachedLocalFogState.bValid = true;
	CachedLocalFogState.RadialExtinction = PocketRadial;
	CachedLocalFogState.HeightExtinction = PocketHeight;
	CachedLocalFogState.Albedo = Albedo;
	++LocalFogDirtyUpdateCount;
}

bool UMurimTimeWeatherSubsystem::DriveAtmosphereProfile(bool bForceImmediate)
{
	if (!AtmosphereProfile.bActive)
	{
		return false;
	}
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	FMurimPhaseWeights Phase{W.Day, W.Dawn, W.Dusk, W.Night};
	if (CachedMpcSnapshot.TimeOfDay01 < 0.5f)
	{
		Phase.Day = W.SunUp * FMath::SmoothStep(AtmosphereProfile.MorningStart, AtmosphereProfile.MorningEnd,
		                                        CachedMpcSnapshot.TimeOfDay01);
		Phase.Dawn = W.SunUp - Phase.Day;
	}
	const FMurimAirState Air = AtmosphereProfile.Evaluate(Phase, CachedMpcSnapshot);
	ApplyAirToLights(FCelestialLights{CachedSunLight.Get(), CachedMoonLight.Get(), bForceImmediate},
	                 WeatherModel.GetSnapshot(), W, Air);
	ASkyLight* const SkyActor = CachedSkyLight.Get();
	ApplyAirToSky(SkyActor ? SkyActor->GetLightComponent() : nullptr, CachedSkyAtmosphere.Get(), Air,
	              IsLowTierIndirectBounceActive());
	ApplyAirToExposure(CachedPostProcessVolume.Get(), Air);
	ProfileExposureBias = Air.EvBias;
	ProfileIndoorBias = Air.IndoorBias;
	ProfileSkyIntensity = Air.SkyIntensity;
	ProfileLowIndoorSky = Air.LowIndoorSky;
	ProfileLowIndoorBias = Air.LowIndoorBias;
	ProfileLowIndoorTint = AirColor(Air.LowIndoorTint);
	ProfileLowLampBounce = AirColor(Air.LowLampBounce);
	ProfileSkyColor = AirColor(Air.SkyColor);
	ProfileEvMin = Air.EvMin;
	ProfileIndoorEvMin = Air.IndoorEvMin;
	ApplyIndoorLight();
	AExponentialHeightFog* const FogActor = CachedHeightFog.Get();
	ApplyAirToFog(FogActor ? FogActor->GetComponent() : nullptr, Air, bForceImmediate);
	ApplyAtmosphereLocalFog(Air.PocketRadial, Air.PocketHeight, AirColor(Air.PocketAlbedo), bForceImmediate);
	return true;
}

void UMurimTimeWeatherSubsystem::StepDuskShadowWake()
{
	if (LastAppliedUrbanLightWeight <= 0.005f || DuskShadowWakeCursor >= ShadowUrbanLightIndices.Num())
	{
		return;
	}
	constexpr int32 ShadowsPerFrame = 5;
	const int32 EndIdx = FMath::Min(DuskShadowWakeCursor + ShadowsPerFrame, ShadowUrbanLightIndices.Num());
	for (int32 Idx = DuskShadowWakeCursor; Idx < EndIdx; ++Idx)
	{
		const int32 LightIdx = ShadowUrbanLightIndices[Idx];
		if (!CachedUrbanLights.IsValidIndex(LightIdx))
		{
			continue;
		}
		FCachedLightEntry& Entry = CachedUrbanLights[LightIdx];
		Entry.bShadowAwake = true;
		if (ULightComponent* LightComp = Entry.LightComp.Get();
		    LightComp && Entry.bWithinDrawRange && LightComp->IsVisible() && !LightComp->CastShadows)
		{
			LightComp->SetCastShadows(true);
		}
	}
	DuskShadowWakeCursor = EndIdx;
}

void UMurimTimeWeatherSubsystem::ResetUrbanLightDrawRange()
{
	bHasLightCullCamPos = false;
	for (FCachedLightEntry& Entry : CachedUrbanLights)
	{
		Entry.bWithinDrawRange = true;
	}
}

void UMurimTimeWeatherSubsystem::ResetUrbanShadowWakeFlags(bool bUrbanLit, bool bForceImmediate, bool bDuskStagger)
{
	if (!bUrbanLit || bDuskStagger)
	{
		DuskShadowWakeCursor = 0;
		for (FCachedLightEntry& Entry : CachedUrbanLights)
		{
			Entry.bShadowAwake = false;
		}
		return;
	}
	if (bForceImmediate)
	{
		DuskShadowWakeCursor = ShadowUrbanLightIndices.Num();
		for (FCachedLightEntry& Entry : CachedUrbanLights)
		{
			Entry.bShadowAwake = Entry.bAllowShadow;
		}
	}
}

void UMurimTimeWeatherSubsystem::ApplyAllUrbanLights(float Weight, bool bUrbanLit, bool bForceImmediate,
                                                     bool bDuskStagger)
{
	ResetUrbanShadowWakeFlags(bUrbanLit, bForceImmediate, bDuskStagger);
	if (!bUrbanLit || bForceImmediate)
	{
		ResetUrbanLightDrawRange();
	}
	for (const FCachedLightEntry& Entry : CachedUrbanLights)
	{
		if (ULightComponent* LightComp = Entry.LightComp.Get())
		{
			const bool bShow = bUrbanLit && Entry.bWithinDrawRange;
			const float TargetIntensity = bShow ? (Entry.BaseIntensity * Weight) : 0.0f;
			const bool bWantShadow = bShow && Entry.bAllowShadow && Entry.bShadowAwake;
			ApplyUrbanLight(*LightComp, TargetIntensity, bShow, bWantShadow);
		}
	}
	if (bDuskStagger)
	{
		StepDuskShadowWake();
	}
}

bool UMurimTimeWeatherSubsystem::IsUrbanLightOutsideDrawRange(const FCachedLightEntry& Entry,
                                                              const ULightComponent& Comp, const FVector& CamPosCm,
                                                              double DrawDistScale)
{
	const double MaxDrawDistanceCm = static_cast<double>(Entry.MaxDrawDistanceCm);
	// Never distance-cull unlimited lights or city-wide landmarks (e.g., 600 m Beacon).
	if (MaxDrawDistanceCm <= 0.0 || MaxDrawDistanceCm >= 50000.0)
	{
		return false;
	}
	constexpr double WakeMarginCm = 1500.0;
	constexpr double SleepMarginCm = 2500.0;
	// UE SceneVisibility checks Distance < MaxDrawDistance * r.LightMaxDrawDistanceScale; adding
	// AttenuationRadiusCm + 15-25 m hysteresis guarantees strictly zero radiance before toggling off light + shadow.
	const double CutoffCm = MaxDrawDistanceCm * DrawDistScale + static_cast<double>(Entry.AttenuationRadiusCm) +
	                        (Entry.bWithinDrawRange ? SleepMarginCm : WakeMarginCm);
	return FVector::DistSquared(Comp.GetComponentLocation(), CamPosCm) > CutoffCm * CutoffCm;
}

void UMurimTimeWeatherSubsystem::UpdateUrbanLightDrawDistanceCulling(bool bForce)
{
	if (!bHasCheckedCameraShelter || LastAppliedUrbanLightWeight <= 0.005f || CachedUrbanLights.IsEmpty())
	{
		return;
	}
#if !UE_BUILD_SHIPPING
	if (LampTestSpill.IsSet())
	{
		return;
	}
#endif
	const double DrawDistScale = GetEffectiveLightDrawDistanceScale();
	constexpr double MoveThresholdCm = 200.0;
	if (!bForce && bHasLightCullCamPos && FMath::IsNearlyEqual(DrawDistScale, LastLightCullDistScale, 1e-3) &&
	    LastCheckedCameraPosCm.Equals(LastLightCullCamPosCm, MoveThresholdCm))
	{
		return;
	}
	bHasLightCullCamPos = true;
	LastLightCullCamPosCm = LastCheckedCameraPosCm;
	LastLightCullDistScale = DrawDistScale;

	const float Weight = LastAppliedUrbanLightWeight;
	for (FCachedLightEntry& Entry : CachedUrbanLights)
	{
		ULightComponent* const LightComp = Entry.LightComp.Get();
		if (!LightComp)
		{
			continue;
		}
		const bool bNextInRange = !IsUrbanLightOutsideDrawRange(Entry, *LightComp, LastCheckedCameraPosCm, DrawDistScale);
		if (bNextInRange == Entry.bWithinDrawRange)
		{
			continue;
		}
		Entry.bWithinDrawRange = bNextInRange;
		const float TargetIntensity = bNextInRange ? (Entry.BaseIntensity * Weight) : 0.0f;
		// Always toggle visibility and shadows together so no visible authored-shadowed lamp can ever leak light.
		const bool bWantShadow = bNextInRange && Entry.bAllowShadow && Entry.bShadowAwake;
		ApplyUrbanLight(*LightComp, TargetIntensity, bNextInRange, bWantShadow);
	}
}

void UMurimTimeWeatherSubsystem::UpdateUrbanAndLowTierLighting(float UrbanLightWeight, bool bForceImmediate)
{
#if !UE_BUILD_SHIPPING
	UrbanLightWeight = LampTestSpill.Get(UrbanLightWeight);
#endif
	const float Weight = FMath::Clamp(UrbanLightWeight, 0.0f, 1.0f);
	const bool bShowLowTierFills = IsLowTierIndirectBounceActive();
	const bool bUrbanLit = Weight > 0.005f;
	const bool bWasUrbanLit = LastAppliedUrbanLightWeight > 0.005f;
	// A fixed step of 0.005 is a tenth of the light while lamps are just coming on, and showed as a jump every second.
	const float Step = FMath::Clamp(Weight * 0.01f, 0.0002f, 0.005f);
	if (bHasAppliedUrbanLighting && bUrbanLit == bWasUrbanLit &&
	    FMath::IsNearlyEqual(LastAppliedUrbanLightWeight, Weight, Step) &&
	    bLastAppliedLowTierBounce == bShowLowTierFills)
	{
		return;
	}
	const bool bDuskStagger = bUrbanLit && !bWasUrbanLit && !bForceImmediate && bHasAppliedUrbanLighting;
	bHasAppliedUrbanLighting = true;
	LastAppliedUrbanLightWeight = Weight;
	bLastAppliedLowTierBounce = bShowLowTierFills;
	ApplyAllUrbanLights(Weight, bUrbanLit, bForceImmediate, bDuskStagger);

	for (const FCachedLightEntry& Entry : CachedLowTierFillLights)
	{
		if (ULightComponent* LightComp = Entry.LightComp.Get())
		{
			ApplyLowTierFillLight(*LightComp, Entry.BaseIntensity, bShowLowTierFills);
		}
	}
	if (AtmosphereProfile.bActive)
	{
		ApplyIndoorLight(); // What the room gives back follows its lamps.
	}
}

void UMurimTimeWeatherSubsystem::DriveLocalFogVolumes(float ShelterFogScale, bool bForceImmediate)
{
	if (CachedLocalFogVolumes.IsEmpty())
	{
		return;
	}
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	const float WeatherMist = FMath::Clamp((CachedMpcSnapshot.MistDensity - 0.05f) / 0.80f, 0.0f, 1.0f);
	const float MistDrive =
	    FMath::Max(WeatherMist, 0.70f * FMath::Clamp(CachedMpcSnapshot.MorningMistWeight, 0.0f, 1.0f));
	const float PhaseBoost = 1.0f + 0.55f * W.Dawn + 0.45f * W.Dusk;
	const float RadialExt = (MistDrive > 0.0f)
	                            ? (FMath::Lerp(0.0f, 0.0115f, MistDrive) * PhaseBoost *
	                               FMath::Lerp(1.0f, 0.55f, W.Night) * FMath::Clamp(ShelterFogScale, 0.25f, 1.0f))
	                            : 0.0f;
	const float HeightExt = RadialExt * 0.50f;
	const FLinearColor Albedo =
	    FLinearColor(0.76f, 0.84f, 0.92f, 1.0f) * W.Day + FLinearColor(0.92f, 0.78f, 0.66f, 1.0f) * W.Dawn +
	    FLinearColor(0.88f, 0.70f, 0.58f, 1.0f) * W.Dusk + FLinearColor(0.18f, 0.26f, 0.42f, 1.0f) * W.Night;

	const float ExtEps = bForceImmediate ? 1e-4f : 1e-3f;
	const float AlbedoEps = bForceImmediate ? 1e-4f : 2e-3f;
	const bool bUnchanged = CachedLocalFogState.bValid &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.RadialExtinction, RadialExt, ExtEps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.HeightExtinction, HeightExt, ExtEps) &&
	                        CachedLocalFogState.Albedo.Equals(Albedo, AlbedoEps);
	if (bUnchanged)
	{
		return;
	}

	for (const TWeakObjectPtr<ULocalFogVolumeComponent>& WeakComp : CachedLocalFogVolumes)
	{
		if (ULocalFogVolumeComponent* Comp = WeakComp.Get())
		{
			Comp->RadialFogExtinction = RadialExt;
			Comp->HeightFogExtinction = HeightExt;
			Comp->FogAlbedo = Albedo;
			Comp->MarkRenderStateDirty();
		}
	}
	CachedLocalFogState.bValid = true;
	CachedLocalFogState.RadialExtinction = RadialExt;
	CachedLocalFogState.HeightExtinction = HeightExt;
	CachedLocalFogState.Albedo = Albedo;
	++LocalFogDirtyUpdateCount;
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

AMurimGameMode* UMurimTimeWeatherSubsystem::ResolveGameModeCached()
{
	if (CachedGameMode.IsValid())
	{
		return CachedGameMode.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		CachedGameMode = World->GetAuthGameMode<AMurimGameMode>();
	}
	return CachedGameMode.Get();
}

UMurimDoorRegistrySubsystem* UMurimTimeWeatherSubsystem::ResolveDoorRegistryCached()
{
	if (CachedDoorRegistry.IsValid())
	{
		return CachedDoorRegistry.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		CachedDoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
	}
	return CachedDoorRegistry.Get();
}

AMurimGhostCamera* UMurimTimeWeatherSubsystem::ResolveGhostCameraCached()
{
	if (CachedGhostCamera.IsValid())
	{
		return CachedGhostCamera.Get();
	}
	if (const AMurimGameMode* GM = ResolveGameModeCached())
	{
		CachedGhostCamera = GM->GetGhostCamera();
	}
	return CachedGhostCamera.Get();
}

void UMurimTimeWeatherSubsystem::StepDoors(UMurimDoorRegistrySubsystem& Doors, float DeltaTime)
{
	const AMurimGameMode* GM = ResolveGameModeCached();
	if (GM && GM->IsHeroActive())
	{
		if (const AMurimHeroCharacter* Hero = GM->GetHero())
		{
			Doors.StepAllDoors(DeltaTime, ClockModel.IsPaused(), Hero->GetDoorBody());
		}
		return;
	}
	AMurimGhostCamera* GhostCam = ResolveGhostCameraCached();
	const double NudgeMargin = GhostCam ? GhostCam->GetCameraConfig().DoorNudgeMarginCm : 18.0;
	Doors.StepAllDoors(DeltaTime, ClockModel.IsPaused(), GhostCam, NudgeMargin);
}

bool UMurimTimeWeatherSubsystem::ResolveViewPose(FMurimViewPose& OutPose)
{
	const AMurimGameMode* GM = ResolveGameModeCached();
	if (GM && GM->IsHeroActive())
	{
		return GM->GetViewPose(OutPose);
	}
	const AMurimGhostCamera* GhostCamera = ResolveGhostCameraCached();
	if (!GhostCamera)
	{
		return false;
	}
	const FMurimGhostCameraPose& Pose = GhostCamera->GetPose();
	OutPose.LensCm = OutPose.BodyCm = FVector(Pose.PositionCm.X, Pose.PositionCm.Y, Pose.PositionCm.Z);
	OutPose.YawDeg = Pose.YawDeg;
	OutPose.PitchDeg = Pose.PitchDeg;
	return true;
}

void UMurimTimeWeatherSubsystem::ApplyCachedVfxParams(UNiagaraComponent* Comp, FVfxPushCache& Cache,
                                                      float SpawnRateScale, float SimSpeed,
                                                      const FVector& WindVec) const
{
	if (!Cache.bValid || !FMath::IsNearlyEqual(Cache.SpawnRateScale, SpawnRateScale, 1e-4f))
	{
		Comp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, SpawnRateScale);
		Cache.SpawnRateScale = SpawnRateScale;
	}
	if (!Cache.bValid || !FMath::IsNearlyEqual(Cache.SimSpeed, SimSpeed, 1e-4f))
	{
		Comp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, SimSpeed);
		Cache.SimSpeed = SimSpeed;
	}
	if (!Cache.bValid || !Cache.WindVec.Equals(WindVec, 1e-4))
	{
		Comp->SetVariableVec3(MurimNiagaraParams::WindVector, WindVec);
		Cache.WindVec = WindVec;
	}
	Cache.bValid = true;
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
}

void UMurimTimeWeatherSubsystem::UpdateNiagaraSystem(EVfxSlot Slot, float SpawnRateScale, float SimSpeed,
                                                     const FVector& WindVec)
{
	const int32 SlotIdx = static_cast<int32>(Slot);
	UNiagaraComponent* Comp = CachedVfxComps[SlotIdx].Get();
	if (!Comp)
	{
		return;
	}
	if (SimSpeed > 0.0f && SpawnRateScale > 0.001f && !bVfxShelterPushed[SlotIdx])
	{
		PushShelterRoofBoxesToVfx(Comp);
		bVfxShelterPushed[SlotIdx] = true;
	}
	ApplyCachedVfxParams(Comp, CachedVfxState[SlotIdx], SpawnRateScale, SimSpeed, WindVec);
	SyncVfxActivation(*Comp, SpawnRateScale, SimSpeed);
}

void UMurimTimeWeatherSubsystem::UpdateFlameVfxSystems(float SimSpeed, const FVector& WindVec)
{
	const float UrbanWeight = FMath::Clamp(CachedMpcSnapshot.UrbanLightWeight, 0.0f, 1.0f);
	if (bHasAppliedFlameVfx && FMath::IsNearlyEqual(LastFlameSimSpeed, SimSpeed, 1e-4f) &&
	    FMath::IsNearlyEqual(LastFlameUrbanWeight, UrbanWeight, 0.01f) && LastFlameWindVec.Equals(WindVec, 0.02))
	{
		return;
	}
	bHasAppliedFlameVfx = true;
	LastFlameSimSpeed = SimSpeed;
	LastFlameUrbanWeight = UrbanWeight;
	LastFlameWindVec = WindVec;

	const double ViewDistScale = GetEffectiveVfxDrawDistanceScale();
	for (FFlameVfxEntry& Entry : CachedFlameVfxComps)
	{
		UNiagaraComponent* Comp = Entry.Comp.Get();
		if (!Comp)
		{
			continue;
		}
		const float SpawnScale = Entry.bIsBeacon ? UrbanWeight : FMath::Lerp(0.35f, 1.0f, UrbanWeight);
		if (!Entry.Cache.bValid || !FMath::IsNearlyEqual(Entry.LastUrbanWeight, UrbanWeight, 1e-4f))
		{
			Comp->SetVariableFloat(MurimNiagaraParams::UrbanLightWeight, UrbanWeight);
			Entry.LastUrbanWeight = UrbanWeight;
		}
		ApplyCachedVfxParams(Comp, Entry.Cache, SpawnScale, SimSpeed, WindVec);
		Entry.bDistanceCulled = ShouldCullVfxByDistance(*Comp, LastCheckedCameraPosCm, bHasCheckedCameraShelter,
		                                                Entry.bDistanceCulled, ViewDistScale);
		ApplyVfxDistanceActivation(*Comp, Entry.bDistanceCulled, SpawnScale, SimSpeed);
	}
}

float UMurimTimeWeatherSubsystem::ComputeLocalVfxSpawnRate(ESJLocalVfxKind Kind) const
{
	const bool bIsWinter = (ClockModel.GetSeason() == EMurimSeason::Winter);
	const float Rain = FMath::Clamp(CachedMpcSnapshot.RainIntensity, 0.0f, 1.0f);
	const float Runoff = FMath::Clamp(static_cast<float>(MotionModel.GetSnapshot().Runoff01), 0.0f, 1.0f);
	const float Urban = FMath::Clamp(CachedMpcSnapshot.UrbanLightWeight, 0.0f, 1.0f);
	const float Wind = FMath::Clamp(CachedMpcSnapshot.WindStrength, 0.0f, 1.0f);

	switch (Kind)
	{
	case ESJLocalVfxKind::Drip:
		return bIsWinter ? 0.0f : FMath::Clamp(FMath::Max(Rain, Runoff), 0.0f, 1.0f);
	case ESJLocalVfxKind::Drain:
		return bIsWinter ? 0.0f : FMath::Clamp(FMath::Max(Rain * 0.90f, Runoff), 0.0f, 1.0f);
	case ESJLocalVfxKind::Splash:
		return bIsWinter ? 0.0f : Rain;
	case ESJLocalVfxKind::Chimney:
		return FMath::Clamp(FMath::Lerp(0.45f, 1.0f, FMath::Max(Urban, bIsWinter ? 0.85f : 0.0f)), 0.0f, 1.0f);
	case ESJLocalVfxKind::Cooking:
		return FMath::Clamp(FMath::Lerp(0.35f, 1.0f, 1.0f - 0.5f * Urban), 0.0f, 1.0f);
	case ESJLocalVfxKind::Incense:
		return FMath::Clamp(FMath::Lerp(0.65f, 1.0f, Urban), 0.0f, 1.0f);
	case ESJLocalVfxKind::Dust:
		return (Rain > 0.25f) ? 0.15f : FMath::Clamp(FMath::Max(0.35f, CachedMpcSnapshot.SunlitMoteWeight), 0.0f, 1.0f);
	case ESJLocalVfxKind::Floaters:
	default:
		return ComputeFloaterSpawnRate(ClockModel.GetSeason(), Wind);
	}
}

bool UMurimTimeWeatherSubsystem::FLocalVfxInputs::LooksLike(const FLocalVfxInputs& Other) const
{
	return Season == Other.Season && FMath::IsNearlyEqual(SimSpeed, Other.SimSpeed, 1e-4f) &&
	       FMath::IsNearlyEqual(Rain, Other.Rain, 0.01f) && FMath::IsNearlyEqual(Runoff, Other.Runoff, 0.01f) &&
	       FMath::IsNearlyEqual(Urban, Other.Urban, 0.01f) && FMath::IsNearlyEqual(Wind, Other.Wind, 0.01f) &&
	       FMath::IsNearlyEqual(SunlitMote, Other.SunlitMote, 0.01f) && WindVec.Equals(Other.WindVec, 0.02);
}

void UMurimTimeWeatherSubsystem::UpdateLocalVfxSystems(float SimSpeed, const FVector& WindVec)
{
	if (CachedLocalVfxComps.IsEmpty())
	{
		return;
	}
	FLocalVfxInputs Inputs;
	Inputs.Season = ClockModel.GetSeason();
	Inputs.SimSpeed = SimSpeed;
	Inputs.Rain = FMath::Clamp(CachedMpcSnapshot.RainIntensity, 0.0f, 1.0f);
	Inputs.Runoff = FMath::Clamp(static_cast<float>(MotionModel.GetSnapshot().Runoff01), 0.0f, 1.0f);
	Inputs.Urban = FMath::Clamp(CachedMpcSnapshot.UrbanLightWeight, 0.0f, 1.0f);
	Inputs.Wind = FMath::Clamp(CachedMpcSnapshot.WindStrength, 0.0f, 1.0f);
	Inputs.SunlitMote = FMath::Clamp(CachedMpcSnapshot.SunlitMoteWeight, 0.0f, 1.0f);
	Inputs.WindVec = WindVec;
	if (bHasAppliedLocalVfx && Inputs.LooksLike(LastLocalVfxInputs))
	{
		return;
	}
	if (Inputs.Rain > 0.0f || Inputs.Runoff > 0.0f)
	{
		ResolvePendingBankRunoffBindings();
	}
	bHasAppliedLocalVfx = true;
	LastLocalVfxInputs = Inputs;
	const float SeasonFloat = static_cast<float>(Inputs.Season);
	const double ViewDistScale = GetEffectiveVfxDrawDistanceScale();
	bool bHasStale = false;
	for (FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		UNiagaraComponent* Comp = Entry.Comp.Get();
		if (!Comp)
		{
			bHasStale = true;
			continue;
		}
		const float SpawnScale = ComputeLocalVfxSpawnRate(Entry.Kind);
		if (Entry.Kind == ESJLocalVfxKind::Floaters)
		{
			Comp->SetVariableFloat(TEXT("User.SeasonIndex"), SeasonFloat);
		}
		ApplyCachedVfxParams(Comp, Entry.Cache, SpawnScale, SimSpeed, WindVec);
		Entry.bDistanceCulled = ShouldCullVfxByDistance(*Comp, LastCheckedCameraPosCm, bHasCheckedCameraShelter,
		                                                Entry.bDistanceCulled, ViewDistScale);
		ApplyVfxDistanceActivation(*Comp, Entry.bDistanceCulled, SpawnScale, SimSpeed);
	}
	if (bHasStale)
	{
		CachedLocalVfxComps.RemoveAll([](const FLocalVfxEntry& Entry) { return !Entry.Comp.IsValid(); });
	}
}

void UMurimTimeWeatherSubsystem::SyncFlameVfxDistanceCulling(float UrbanWeight, float SimSpeed, const FVector& WindVec,
                                                             double ViewDistScale)
{
	for (FFlameVfxEntry& Entry : CachedFlameVfxComps)
	{
		UNiagaraComponent* Comp = Entry.Comp.Get();
		if (!Comp)
		{
			continue;
		}
		const bool bNextCulled =
		    ShouldCullVfxByDistance(*Comp, LastCheckedCameraPosCm, true, Entry.bDistanceCulled, ViewDistScale);
		if (bNextCulled == Entry.bDistanceCulled)
		{
			continue;
		}
		Entry.bDistanceCulled = bNextCulled;
		const float SpawnScale = Entry.bIsBeacon ? UrbanWeight : FMath::Lerp(0.35f, 1.0f, UrbanWeight);
		if (!bNextCulled)
		{
			if (!Entry.Cache.bValid || !FMath::IsNearlyEqual(Entry.LastUrbanWeight, UrbanWeight, 1e-4f))
			{
				Comp->SetVariableFloat(MurimNiagaraParams::UrbanLightWeight, UrbanWeight);
				Entry.LastUrbanWeight = UrbanWeight;
			}
			ApplyCachedVfxParams(Comp, Entry.Cache, SpawnScale, SimSpeed, WindVec);
		}
		ApplyVfxDistanceActivation(*Comp, bNextCulled, SpawnScale, SimSpeed);
	}
}

void UMurimTimeWeatherSubsystem::SyncLocalVfxDistanceCulling(float SeasonFloat, float SimSpeed, const FVector& WindVec,
                                                             double ViewDistScale)
{
	for (FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		UNiagaraComponent* Comp = Entry.Comp.Get();
		if (!Comp)
		{
			continue;
		}
		const bool bNextCulled =
		    ShouldCullVfxByDistance(*Comp, LastCheckedCameraPosCm, true, Entry.bDistanceCulled, ViewDistScale);
		if (bNextCulled == Entry.bDistanceCulled)
		{
			continue;
		}
		Entry.bDistanceCulled = bNextCulled;
		const float SpawnScale = ComputeLocalVfxSpawnRate(Entry.Kind);
		if (!bNextCulled)
		{
			if (Entry.Kind == ESJLocalVfxKind::Floaters)
			{
				Comp->SetVariableFloat(TEXT("User.SeasonIndex"), SeasonFloat);
			}
			ApplyCachedVfxParams(Comp, Entry.Cache, SpawnScale, SimSpeed, WindVec);
		}
		ApplyVfxDistanceActivation(*Comp, bNextCulled, SpawnScale, SimSpeed);
	}
}

void UMurimTimeWeatherSubsystem::UpdateVfxDistanceCulling(bool bForce)
{
	if (!bHasCheckedCameraShelter || ClockModel.IsPaused())
	{
		return;
	}
	const double ViewDistScale = GetEffectiveVfxDrawDistanceScale();
	constexpr double MoveThresholdCm = 200.0;
	if (!bForce && bHasVfxCullCamPos && FMath::IsNearlyEqual(ViewDistScale, LastVfxViewDistScale, 1e-3) &&
	    LastCheckedCameraPosCm.Equals(LastVfxCullCamPosCm, MoveThresholdCm))
	{
		return;
	}
	bHasVfxCullCamPos = true;
	LastVfxCullCamPosCm = LastCheckedCameraPosCm;
	LastVfxViewDistScale = ViewDistScale;

	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	const float SimSpeed = S.bSimulationPaused ? 0.0f : 1.0f;
	const FVector WindVec(S.WindDirection.X * S.WindGustStrength, S.WindDirection.Y * S.WindGustStrength, 0.0);
	const float UrbanWeight = FMath::Clamp(CachedMpcSnapshot.UrbanLightWeight, 0.0f, 1.0f);
	const float SeasonFloat = static_cast<float>(ClockModel.GetSeason());
	SyncFlameVfxDistanceCulling(UrbanWeight, SimSpeed, WindVec, ViewDistScale);
	SyncLocalVfxDistanceCulling(SeasonFloat, SimSpeed, WindVec, ViewDistScale);
}

void UMurimTimeWeatherSubsystem::DeactivateInactiveWeatherVfx() const
{
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UNiagaraComponent* Comp = CachedVfxComps[Idx].Get();
		if (Comp && GetVfxSpawnRateForSlot(Idx, CachedMpcSnapshot) <= 0.001f)
		{
			Comp->DeactivateImmediate();
		}
	}
	for (const FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		UNiagaraComponent* Comp = Entry.Comp.Get();
		if (Comp && ComputeLocalVfxSpawnRate(Entry.Kind) <= 0.001f)
		{
			Comp->DeactivateImmediate();
		}
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationDeactivated()
{
	HandleApplicationFocusLost();
}

void UMurimTimeWeatherSubsystem::SyncWorldPauseState() const
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || !World->GetFirstPlayerController())
	{
		return;
	}
	const bool bWantWorldPaused = !bTitleScreenMode && ClockModel.IsPaused();
	if (UGameplayStatics::IsGamePaused(World) != bWantWorldPaused)
	{
		UGameplayStatics::SetGamePaused(World, bWantWorldPaused);
	}
}
