#include "Core/MurimTimeWeatherSubsystem.h"
#include "Core/MurimTimeWeatherInternal.h"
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
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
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
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Scalability.h"
#include "Settings/MurimUserSettings.h"
#include "UnrealEngine.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
using MurimTimeWeatherInternal::ApplyUrbanLight;
using MurimTimeWeatherInternal::ComputeCombinedValleyMistRate;
using MurimTimeWeatherInternal::ComputeMistOnlyRate;
using MurimTimeWeatherInternal::ComputeTimePhaseWeights;
using MurimTimeWeatherInternal::FTimePhaseWeights;
using MurimTimeWeatherInternal::GetVfxSpawnRateForSlot;

struct FFogTargetParams
{
	float Density = 0.0035f;
	float StartDistance = 14000.0f;
	float MaxOpacity = 0.45f;
	FLinearColor Color = FLinearColor(0.68f, 0.77f, 0.88f, 1.0f);
};

FVector ToSafeNormalVector(const FMurimVec3& V)
{
	return FVector(V.X, V.Y, V.Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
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
	UpdateWindowLighting(Air.SunLux);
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

void UMurimTimeWeatherSubsystem::UpdateWindowLighting(float SunLux)
{
	// Sky through an opening persists when the lamps go out. The blended profile gives
	// the full night pool at 0 lux, about twice that in rain and four times at clear noon.
	constexpr float ClearNoonLux = 9.6f;
	const float Daylight = FMath::Sqrt(FMath::Clamp(SunLux / ClearNoonLux, 0.0f, 1.0f));
	const float Scale = bTitleScreenMode ? 0.0f : 1.0f + 3.0f * Daylight;
	// Skip imperceptible weather changes across the city. Always land on the exact endpoints.
	if (LastWindowLightScale == Scale ||
	    (Scale > 1.0f && Scale < 4.0f && FMath::IsNearlyEqual(Scale, LastWindowLightScale, .01f)))
	{
		return;
	}
	LastWindowLightScale = Scale;
	for (const FCachedLightEntry& Entry : CachedWindowLights)
	{
		if (ULightComponent* Window = Entry.LightComp.Get())
		{
			ApplyUrbanLight(*Window, Entry.BaseIntensity * Scale, Scale > 0.0f, false);
		}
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
